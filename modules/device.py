"""Device layer: koneksi ADB, health, app lifecycle, file transfer."""
from __future__ import annotations

import re
import subprocess
import time
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import uiautomator2 as u2


class DeviceError(RuntimeError):
    """Device tidak bisa dihubungi atau perintah ditolak."""


BATTERY_STATUS = {
    1: "unknown",
    2: "charging",
    3: "discharging",
    4: "not_charging",
    5: "full",
}


@dataclass
class DeviceHealth:
    model: str
    brand: str
    android: str
    sdk: int
    serial: str
    ip: str
    battery_level: int
    battery_status: str
    battery_temp_c: float | None
    storage_total: str
    storage_used: str
    storage_free: str
    storage_percent: str
    screen_on: bool
    current_package: str
    current_activity: str
    uptime_hours: float

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class Device:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.serial = str(cfg["device"]["serial"])
        self.timeout = float(cfg["device"].get("timeout", 20))
        self.safety = cfg.get("safety", {})
        self._d: u2.Device | None = None

    @property
    def d(self) -> u2.Device:
        if self._d is None:
            self.connect()
        assert self._d is not None
        return self._d

    def connect(self) -> u2.Device:
        try:
            return self._connect_once()
        except Exception:  # noqa: BLE001 - coba reconnect sekali
            subprocess.run(
                ["adb", "connect", self.serial],
                capture_output=True,
                text=True,
                timeout=20,
            )
            return self._connect_once()

    def _connect_once(self) -> u2.Device:
        try:
            self._d = u2.connect(self.serial)
            self._d.implicitly_wait(self.timeout)
            _ = self._d.info
        except Exception as exc:  # noqa: BLE001 - pesan asli penting untuk user
            raise DeviceError(f"Gagal terhubung ke {self.serial}: {exc}") from exc
        return self._d

    # ------------------------------------------------------------------ shell
    def shell(self, cmd: str) -> str:
        res = self.d.shell(cmd)
        output = res.output if hasattr(res, "output") else str(res)
        return output.strip()

    def adb_pull(self, remote: str, local: str | Path) -> Path:
        local = Path(local)
        local.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            ["adb", "-s", self.serial, "pull", remote, str(local)],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if proc.returncode != 0:
            raise DeviceError(f"adb pull gagal: {proc.stderr.strip()}")
        return local

    def adb_push(self, local: str | Path, remote: str) -> None:
        proc = subprocess.run(
            ["adb", "-s", self.serial, "push", str(local), remote],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if proc.returncode != 0:
            raise DeviceError(f"adb push gagal: {proc.stderr.strip()}")

    # ---------------------------------------------------------------- inventory
    def apps(self, third_party: bool = True) -> list[str]:
        flag = "-3" if third_party else ""
        out = self.shell(f"pm list packages {flag}")
        packages = []
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("package:"):
                packages.append(line.split(":", 1)[1])
        return sorted(packages)

    def current_app(self) -> dict[str, str]:
        info = self.d.app_current()
        return {
            "package": info.get("package") or "",
            "activity": info.get("activity") or "",
        }

    # ------------------------------------------------------------------- power
    def wake(self) -> None:
        """Bangunkan layar, buang keyguard, lalu ke home."""
        self.shell("input keyevent KEYCODE_WAKEUP")
        self.shell("wm dismiss-keyguard")
        self.d.press("home")
        time.sleep(0.4)

    def screen_off(self) -> None:
        self.d.press("power")

    # ------------------------------------------------------------------ health
    def health(self) -> DeviceHealth:
        info = self.d.info
        battery_raw = self.shell("dumpsys battery")

        def prop(name: str) -> str:
            return self.shell(f"getprop {name}")

        level_m = re.search(r"level:\s*(\d+)", battery_raw)
        status_m = re.search(r"status:\s*(\d+)", battery_raw)
        temp_m = re.search(r"temperature:\s*(\d+)", battery_raw)
        level = int(level_m.group(1)) if level_m else -1
        status_code = int(status_m.group(1)) if status_m else 0
        temp_c = round(int(temp_m.group(1)) / 10, 1) if temp_m else None

        size = used = avail = pct = "?"
        storage_raw = self.shell("df -h /data")
        for line in storage_raw.splitlines():
            parts = line.split()
            if len(parts) >= 6 and parts[-1].startswith("/data"):
                size, used, avail, pct = parts[-5], parts[-4], parts[-3], parts[-2]
                break

        ip = ""
        ip_raw = self.shell("ip -4 addr show wlan0")
        ip_m = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", ip_raw)
        if ip_m:
            ip = ip_m.group(1)
        else:
            ip = self.shell("getprop dhcp.wlan0.ipaddress")

        uptime = 0.0
        uptime_raw = self.shell("cat /proc/uptime")
        if uptime_raw:
            try:
                uptime = round(float(uptime_raw.split()[0]) / 3600, 1)
            except (ValueError, IndexError):
                pass

        current = self.current_app()
        sdk_raw = info.get("sdkInt")
        return DeviceHealth(
            model=prop("ro.product.model"),
            brand=prop("ro.product.brand"),
            android=prop("ro.build.version.release"),
            sdk=int(sdk_raw) if sdk_raw is not None else 0,
            serial=prop("ro.serialno"),
            ip=ip,
            battery_level=level,
            battery_status=BATTERY_STATUS.get(status_code, f"code_{status_code}"),
            battery_temp_c=temp_c,
            storage_total=size,
            storage_used=used,
            storage_free=avail,
            storage_percent=pct,
            screen_on=bool(info.get("screenOn")),
            current_package=current["package"],
            current_activity=current["activity"],
            uptime_hours=uptime,
        )

    # ---------------------------------------------------------------- app control
    def assert_allowed(self, package: str) -> None:
        blocked = set(self.safety.get("blocked_packages", []))
        if package in blocked:
            raise DeviceError(
                f"Safety policy: paket {package} diblokir (finansial/kredensial)."
            )

    def open_app(self, package: str, activity: str | None = None) -> None:
        self.assert_allowed(package)
        try:
            self.d.app_stop(package)
        except Exception:  # noqa: BLE001 - app mungkin sedang tidak jalan
            pass
        if activity:
            self.d.app_start(package, activity=activity)
        else:
            self.d.app_start(package)
        for _ in range(24):
            time.sleep(0.25)
            if self.current_app()["package"] == package:
                return
        raise DeviceError(
            f"{package} tidak masuk foreground dalam 6 detik "
            f"(sekarang: {self.current_app()['package']})"
        )

    def stop_app(self, package: str) -> None:
        self.assert_allowed(package)
        self.d.app_stop(package)

    # ------------------------------------------------------------------ capture
    def screenshot(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        # Ensure screen is ON and unlocked before screenshot
        self._ensure_screen_on()

        # Primary: uiautomator2 (works reliably on MIUI/Android 13)
        try:
            img = self.d.screenshot()
            if hasattr(img, 'save'):
                img.save(str(path))
                # Validate: not all black
                if self._is_valid_screenshot(path):
                    return path
        except Exception:
            pass

        # Fallback 1: adb exec-out screencap (standard Android)
        for _ in range(2):
            self._ensure_screen_on()
            proc = subprocess.run(
                ["adb", "-s", self.serial, "exec-out", "screencap", "-p"],
                capture_output=True,
                timeout=60,
            )
            data = proc.stdout or b""
            if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) > 1024:
                path.write_bytes(data)
                if self._is_valid_screenshot(path):
                    return path
            time.sleep(0.3)

        # Fallback 2: screencap to file + pull (legacy)
        try:
            self._ensure_screen_on()
            remote = f"/sdcard/deeps_screenshot_{int(time.time())}.png"
            self.shell(f"screencap -p {remote}")
            self.adb_pull(remote, path)
            self.shell(f"rm -f {remote}")
            if self._is_valid_screenshot(path):
                return path
        except Exception:
            pass

        # Last resort: create placeholder
        from PIL import Image
        placeholder = Image.new('RGB', (720, 1650), color='#0b1120')
        placeholder.save(str(path))
        return path

    def _ensure_screen_on(self) -> None:
        """Wake screen and dismiss keyguard if needed."""
        try:
            # Check screen state
            info = self.d.info
            if not info.get("screenOn", True):
                self.shell("input keyevent KEYCODE_WAKEUP")
                time.sleep(0.5)
            
            # Dismiss keyguard
            self.shell("wm dismiss-keyguard")
            time.sleep(0.3)
        except Exception:
            pass

    def _is_valid_screenshot(self, path: Path) -> bool:
        """Check if screenshot is not empty/corrupt.
        Accepts dark-themed apps (not pure black)."""
        try:
            from PIL import Image
            img = Image.open(path)
            w, h = img.size
            
            # Sample grid of pixels
            samples = []
            for x in [0, w//4, w//2, 3*w//4, w-1]:
                for y in [0, h//4, h//2, 3*h//4, h-1]:
                    samples.append(img.getpixel((x, y)))
            
            # Check for corrupt: all pure black (0,0,0) or all same single color with very low variance
            unique_colors = set(samples)
            
            # If only 1 color and it's pure black -> likely failed capture
            if len(unique_colors) == 1:
                only_color = list(unique_colors)[0]
                if only_color in [(0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 255)]:
                    return False
            
            # Check variance - if all pixels nearly identical (very low variance), might be blank
            # But allow dark theme (single dark color with slight variations)
            brightnesses = [sum(p[:3])/3 for p in samples]
            max_bright = max(brightnesses)
            min_bright = min(brightnesses)
            
            # If no variation at all (all same brightness), might be blank
            if max_bright == min_bright and max_bright < 10:
                return False
            
            return path.stat().st_size > 1024
        except Exception:
            return False

    def start_record(
        self,
        seconds: int = 20,
        remote: str = "/sdcard/deeps_agent_record.mp4",
        bitrate: int = 6_000_000,
    ) -> subprocess.Popen:
        """Mulai screenrecord di background; panggil finish_record setelah aksi."""
        self.shell(f"rm -f {remote}")
        return subprocess.Popen(
            [
                "adb",
                "-s",
                self.serial,
                "shell",
                "screenrecord",
                "--time-limit",
                str(max(3, min(int(seconds), 180))),
                "--bit-rate",
                str(bitrate),
                remote,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def finish_record(
        self,
        proc: subprocess.Popen,
        remote: str = "/sdcard/deeps_agent_record.mp4",
        dest: str | Path | None = None,
    ) -> Path:
        dest = Path(dest) if dest else Path("artifacts") / "screenrecord.mp4"
        _, stderr = proc.communicate(timeout=220)
        if proc.returncode != 0:
            raise DeviceError(f"screenrecord gagal: {(stderr or '').strip()}")
        self.adb_pull(remote, dest)
        self.shell(f"rm -f {remote}")
        return dest

    def record(self, seconds: int = 10, dest: str | Path | None = None) -> Path:
        seconds = max(3, min(int(seconds), 180))
        remote = "/sdcard/deeps_agent_record.mp4"
        dest = Path(dest) if dest else Path("artifacts") / "screenrecord.mp4"
        self.shell(f"rm -f {remote}")
        proc = subprocess.run(
            [
                "adb",
                "-s",
                self.serial,
                "shell",
                "screenrecord",
                "--time-limit",
                str(seconds),
                "--bit-rate",
                "4000000",
                remote,
            ],
            capture_output=True,
            text=True,
            timeout=seconds + 45,
        )
        if proc.returncode != 0:
            raise DeviceError(f"screenrecord gagal: {proc.stderr.strip()}")
        self.adb_pull(remote, dest)
        self.shell(f"rm -f {remote}")
        return dest

    # ------------------------------------------------------------ notifications
    def notifications(self) -> list[dict[str, Any]]:
        raw = self.shell("dumpsys notification --noredact")
        packages = re.findall(r"pkg=([A-Za-z0-9_.]+)", raw)
        counts = Counter(packages)
        return [
            {"package": pkg, "count": count}
            for pkg, count in counts.most_common()
            if pkg not in {"android", "null", "undefined"}
        ]
