"""Eksekusi perintah di Termux lewat UI automation.

Termux tidak mengizinkan `run-as` atau intent RUN_COMMAND dari shell ADB
(butuh permission khusus). Jalur yang terbukti: tulis script ke /sdcard,
buka Termux, ketik `bash <script>`, lalu baca file output/status.

Ini tetap eksekusi nyata di dalam Termux (bukan di PC), dan tidak butuh root.
"""
from __future__ import annotations

import re
import shlex
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from modules.errors import TermuxError
from modules.logging import get_logger
from modules.safety import SafetyPolicy

PACKAGE = "com.termux"
ACTIVITY = f"{PACKAGE}/.app.TermuxActivity"
BASH = "/data/data/com.termux/files/usr/bin/bash"
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def _q(value: str) -> str:
    return shlex.quote(str(value))


def render_script(command: str, out_path: str, status_path: str) -> str:
    """Script bash yang menangkap stdout/stderr dan exit code."""
    return (
        f"#!{BASH}\n"
        "{\n"
        f"{command}\n"
        "} > " + _q(out_path) + " 2>&1\n"
        "echo $? > " + _q(status_path) + "\n"
    )


class TermuxRunner:
    def __init__(self, device: Any, cfg: dict):
        self.device = device
        self.cfg = cfg
        settings = cfg.get("termux") or {}
        self.work_dir = str(settings.get("work_dir", "/sdcard/agent/termux")).rstrip("/")
        self.timeout = float(settings.get("timeout", 90))
        self.fresh = bool(settings.get("fresh", True))
        self.policy = SafetyPolicy(cfg)
        self.logger = get_logger("termux")

    # ------------------------------------------------------------------ status
    def _shell(self, command: str, timeout: int = 60) -> tuple[int, str]:
        proc = subprocess.run(
            ["adb", "-s", self.device.serial, "shell", command],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = ((proc.stdout or "") + (proc.stderr or "")).strip()
        return proc.returncode, output

    def available(self) -> bool:
        code, output = self._shell(f"pm list packages {PACKAGE}")
        return code == 0 and PACKAGE in output

    def storage_granted(self) -> bool:
        code, output = self._shell(f"dumpsys package {PACKAGE}")
        if code != 0:
            return False
        return bool(
            re.search(
                r"android\.permission\.READ_EXTERNAL_STORAGE: granted=true", output
            )
        )

    def ensure_ready(self) -> None:
        if not self.available():
            raise TermuxError("Termux tidak terpasang di device.")
        if not self.storage_granted():
            raise TermuxError(
                "Termux belum punya izin storage. Jalankan sekali di HP: "
                "buka Termux lalu `termux-setup-storage`, atau dari PC: "
                f"adb shell pm grant {PACKAGE} android.permission.READ_EXTERNAL_STORAGE "
                f"&& adb shell pm grant {PACKAGE} android.permission.WRITE_EXTERNAL_STORAGE"
            )

    # ------------------------------------------------------------------ launch
    def _launch(self) -> None:
        if self.fresh:
            self.device.shell(f"am force-stop {PACKAGE}")
        self.device.shell(f"am start -n {ACTIVITY}")
        for _ in range(20):
            time.sleep(0.4)
            if self.device.current_app()["package"] == PACKAGE:
                return
        raise TermuxError("Termux tidak masuk foreground.")

    def _focus_terminal(self) -> None:
        width, height = self.device.d.window_size()
        self.device.shell(f"input tap {width // 2} {int(height * 0.42)}")
        time.sleep(0.5)

    def _type(self, text: str) -> None:
        encoded = text.replace(" ", "%s")
        proc = subprocess.run(
            ["adb", "-s", self.device.serial, "shell", "input", "text", encoded],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            raise TermuxError(f"input text gagal: {proc.stderr.strip()}")

    # --------------------------------------------------------------------- run
    def run(self, command: str, timeout: float | None = None) -> dict:
        self.policy.assert_shell(command)
        self.ensure_ready()
        timeout = float(timeout or self.timeout)
        self._shell(f"mkdir -p {_q(self.work_dir)}")

        run_id = str(int(time.time() * 1000))
        script_remote = f"{self.work_dir}/run_{run_id}.sh"
        out_remote = f"{self.work_dir}/out_{run_id}.txt"
        status_remote = f"{self.work_dir}/status_{run_id}.txt"
        script = render_script(command, out_remote, status_remote)

        with tempfile.TemporaryDirectory() as tmp:
            script_local = Path(tmp) / f"run_{run_id}.sh"
            script_local.write_text(script, encoding="utf-8")
            self.device.adb_push(script_local, script_remote)

        started = time.time()
        self._launch()
        self._focus_terminal()
        self._type(f"bash {script_remote}")
        time.sleep(0.3)
        self.device.shell("input keyevent 66")

        status_value: int | None = None
        deadline = started + timeout
        while time.time() < deadline:
            time.sleep(0.8)
            code, output = self._shell(f"cat {_q(status_remote)} 2>/dev/null")
            text = output.strip()
            if code == 0 and text.isdigit():
                status_value = int(text)
                break

        if status_value is None:
            raise TermuxError(
                f"Perintah Termux tidak selesai dalam {timeout:.0f}s. "
                f"Script: {script_remote}. Cek layar Termux."
            )

        code, output = self._shell(f"cat {_q(out_remote)} 2>/dev/null")
        output = ANSI_RE.sub("", output) if code == 0 else ""
        elapsed = round(time.time() - started, 1)
        self.logger.info(
            "termux command status=%s elapsed=%ss", status_value, elapsed
        )
        return {
            "command": command,
            "status": status_value,
            "output": output[:12000],
            "script": script_remote,
            "out": out_remote,
            "elapsed_seconds": elapsed,
        }
