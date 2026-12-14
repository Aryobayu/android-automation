"""Connection manager: wireless ADB yang tahan putus, lock, preflight."""
from __future__ import annotations

import fcntl
import os
import re
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from modules.device import Device, DeviceError
from modules.errors import DeviceBusy, DeviceOffline
from modules.logging import get_logger


class DeviceLock:
    """Satu workflow per device. Lock antar-proses lewat file lock."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fd: int | None = None

    def acquire(self, timeout: float = 60, poll: float = 0.5) -> None:
        deadline = time.time() + max(1, timeout)
        self._fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o644)
        while True:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                os.ftruncate(self._fd, 0)
                os.write(self._fd, str(os.getpid()).encode())
                return
            except BlockingIOError:
                if time.time() >= deadline:
                    os.close(self._fd)
                    self._fd = None
                    raise DeviceBusy(
                        f"Device sedang dipakai proses lain (lock: {self.path})."
                    )
                time.sleep(poll)

    def release(self) -> None:
        if self._fd is not None:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_UN)
            finally:
                os.close(self._fd)
                self._fd = None

    def __enter__(self) -> "DeviceLock":
        self.acquire()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.release()


def _to_gb(value: str) -> float:
    match = re.match(r"([\d.]+)\s*([KMGT])", (value or "").upper())
    if not match:
        return 0.0
    number = float(match.group(1))
    unit = match.group(2)
    factor = {"K": 1 / 1024 / 1024, "M": 1 / 1024, "G": 1, "T": 1024}[unit]
    return number * factor


class ConnectionManager:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.logger = get_logger("connection")
        self.device = Device(cfg)
        self.serial = str(cfg["device"]["serial"]).strip()
        self.lock = DeviceLock(Path(cfg["paths"]["runs"]) / ".device.lock")

    # -------------------------------------------------------------- discovery
    def discover_serial(self) -> str | None:
        if not self.cfg["device"].get("auto_discover", True):
            return None
        try:
            proc = subprocess.run(
                ["adb", "mdns", "services"],
                capture_output=True,
                text=True,
                timeout=15,
            )
        except (subprocess.SubprocessError, FileNotFoundError):
            return None
        for line in proc.stdout.splitlines():
            if "_adb-tls-connect._tcp" not in line:
                continue
            match = re.search(r"(\d{1,3}(?:\.\d{1,3}){3}):(\d+)", line)
            if match:
                serial = f"{match.group(1)}:{match.group(2)}"
                self.logger.info("mDNS discovered device %s", serial)
                return serial
        return None

    def _set_serial(self, serial: str) -> None:
        if serial == self.serial:
            return
        self.serial = serial
        self.device.serial = serial
        self.device._d = None

    # ---------------------------------------------------------------- connect
    def connect(self) -> Device:
        attempts = int(self.cfg["device"].get("reconnect_attempts", 3))
        last_error: Exception | None = None
        for attempt in range(1, attempts + 1):
            try:
                self.device.connect()
                state = self._adb_state()
                if state == "device":
                    self.logger.info("connected to %s", self.serial)
                    return self.device
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                self.logger.warning("connect attempt %s failed: %s", attempt, exc)

            subprocess.run(
                ["adb", "connect", self.serial],
                capture_output=True,
                text=True,
                timeout=20,
            )

            if attempt == 1:
                discovered = self.discover_serial()
                if discovered and discovered != self.serial:
                    self._set_serial(discovered)
            time.sleep(1.0)
        raise DeviceOffline(
            f"Tidak bisa terhubung ke {self.serial} setelah {attempts} percobaan: {last_error}"
        )

    def _adb_state(self, serial: str | None = None) -> str:
        target = serial or self.serial
        try:
            proc = subprocess.run(
                ["adb", "-s", target, "get-state"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return proc.stdout.strip() or proc.stderr.strip()
        except subprocess.SubprocessError:
            return "offline"

    # ------------------------------------------------------------- lifecycle
    def reconnect(self) -> bool:
        self.logger.warning("reconnecting device %s", self.serial)
        try:
            self.device._d = None
            self.device.connect()
            return self._adb_state() == "device"
        except Exception:  # noqa: BLE001
            return False

    def ensure_online(self) -> Device:
        if self._adb_state() != "device":
            if not self.reconnect():
                return self.connect()
        try:
            _ = self.device.d.info
        except DeviceError:
            self.reconnect()
        return self.device

    def preflight(self) -> dict:
        device = self.ensure_online()
        health = device.health()
        warnings: list[str] = []

        min_battery = float(self.cfg["device"].get("min_battery", 10))
        if health.battery_level >= 0 and health.battery_level <= 5:
            raise DeviceOffline(f"Baterai terlalu rendah: {health.battery_level}%.")
        if health.battery_level < min_battery:
            warnings.append(f"Baterai rendah: {health.battery_level}%.")

        free_gb = _to_gb(health.storage_free)
        min_storage = float(self.cfg["device"].get("min_storage_gb", 1))
        if 0 < free_gb < 0.2:
            raise DeviceOffline(f"Storage hampir penuh: {health.storage_free}.")
        if 0 < free_gb < min_storage:
            warnings.append(f"Storage rendah: {health.storage_free}.")

        if not health.screen_on:
            device.wake()
            warnings.append("Layar mati; sudah dibangunkan.")

        return {
            "ok": True,
            "serial": self.serial,
            "model": health.model,
            "android": health.android,
            "battery": health.battery_level,
            "storage_free": health.storage_free,
            "warnings": warnings,
            "health": health.as_dict(),
        }

    @contextmanager
    def session(self, lock_timeout: float = 60):
        """Lock device, pastikan online, yield Device, lalu lepas lock."""
        with self.lock:
            device = self.ensure_online()
            yield device
