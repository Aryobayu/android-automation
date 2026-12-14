"""Manajemen berkas di device: push/pull, unzip, ZArchiver, install APK.

Unzip memakai `/system/bin/unzip` di Android (tersedia di perangkat ini).
ZArchiver dipakai sebagai jalur visual/manual; ekstraksi otomatis tetap
memakai unzip sistem supaya deterministik.
"""
from __future__ import annotations

import shlex
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

from modules.errors import FileOperationError, SafetyViolation
from modules.logging import get_logger
from modules.safety import SafetyPolicy

SAFE_PREFIXES = ("/sdcard/", "/storage/emulated/0/")


def _q(value: str) -> str:
    return shlex.quote(str(value))


def create_zip(files: dict[str, str], target: str | Path) -> Path:
    """Buat zip dari mapping nama-file -> isi teks (untuk test/selftest)."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return target


class DeviceFiles:
    def __init__(self, device: Any, cfg: dict):
        self.device = device
        self.cfg = cfg
        self.work_dir = str(
            (cfg.get("files") or {}).get("work_dir", "/sdcard/agent/files")
        ).rstrip("/")
        self.policy = SafetyPolicy(cfg)
        self.logger = get_logger("files")
        self.timeout = 180

    # ------------------------------------------------------------------ shell
    def _shell(self, command: str, timeout: int | None = None) -> tuple[int, str]:
        proc = subprocess.run(
            ["adb", "-s", self.device.serial, "shell", command],
            capture_output=True,
            text=True,
            timeout=timeout or self.timeout,
        )
        output = ((proc.stdout or "") + (proc.stderr or "")).strip()
        return proc.returncode, output

    def ensure_dir(self, path: str | None = None) -> str:
        target = (path or self.work_dir).rstrip("/")
        code, output = self._shell(f"mkdir -p {_q(target)}")
        if code != 0:
            raise FileOperationError(f"mkdir {target} gagal: {output}")
        return target

    # ------------------------------------------------------------------ transfer
    def push(self, local: str | Path, remote: str | None = None) -> str:
        local = Path(local)
        if not local.exists():
            raise FileOperationError(f"File lokal tidak ada: {local}")
        remote = remote or f"{self.work_dir}/{local.name}"
        parent = remote.rsplit("/", 1)[0]
        self.ensure_dir(parent)
        self.device.adb_push(local, remote)
        return remote

    def pull(self, remote: str, local: str | Path) -> Path:
        return self.device.adb_pull(remote, local)

    def read_text(self, remote: str, limit: int = 200_000) -> str:
        code, output = self._shell(f"cat {_q(remote)}")
        if code != 0:
            raise FileOperationError(f"cat {remote} gagal: {output}")
        return output[:limit]

    def listdir(self, remote: str, limit: int = 200) -> list[str]:
        code, output = self._shell(f"ls -1 {_q(remote)} 2>/dev/null | head -{limit}")
        if code != 0:
            return []
        return [line for line in output.splitlines() if line.strip()]

    # ------------------------------------------------------------------- unzip
    def _has_unzip(self) -> bool:
        code, output = self._shell("command -v unzip || ls /system/bin/unzip 2>/dev/null")
        return code == 0 and "unzip" in output

    def _check_dest(self, dest: str) -> None:
        if not dest.startswith(SAFE_PREFIXES):
            raise SafetyViolation(
                f"Destinasi {dest} di luar storage aman (/sdcard). Diblokir."
            )

    def extract(
        self,
        archive: str | Path,
        dest: str | None = None,
        engine: str = "auto",
    ) -> dict:
        """Ekstrak zip. `archive` boleh path host atau path device."""
        self.ensure_dir()
        local_path = Path(archive)
        is_local = local_path.exists()
        if not is_local and not str(archive).startswith("/"):
            raise FileOperationError(
                f"Arsip tidak ditemukan sebagai file host maupun path device: {archive}"
            )

        name = local_path.stem if is_local else Path(str(archive)).stem
        dest = dest or f"{self.work_dir}/extracted_{name}_{int(time.time())}"
        self._check_dest(dest)
        self.ensure_dir(dest)

        source_remote = (
            self.push(local_path, f"{self.work_dir}/{local_path.name}")
            if is_local
            else str(archive)
        )
        code, source_check = self._shell(f"ls -l {_q(source_remote)}")
        if code != 0:
            raise FileOperationError(f"Arsip device tidak ada: {source_check}")

        chosen = engine
        if engine not in {"auto", "device", "host"}:
            raise FileOperationError("engine harus auto/device/host.")
        if engine == "auto":
            chosen = "device" if self._has_unzip() else "host"

        if chosen == "device":
            code, output = self._shell(
                f"unzip -o -q {_q(source_remote)} -d {_q(dest)}", timeout=300
            )
            if code != 0:
                if engine == "auto":
                    self.logger.warning("unzip device gagal, fallback host: %s", output)
                    chosen = "host"
                else:
                    raise FileOperationError(f"unzip device gagal: {output}")

        if chosen == "host":
            if not is_local:
                with tempfile.TemporaryDirectory() as tmp:
                    pulled = Path(tmp) / Path(source_remote).name
                    self.pull(source_remote, pulled)
                    self._extract_host(pulled, dest)
            else:
                self._extract_host(local_path, dest)

        files = self.list_files(dest)
        if not files:
            raise FileOperationError(f"Ekstraksi selesai tapi {dest} kosong.")
        return {
            "engine": chosen,
            "source": source_remote,
            "dest": dest,
            "files": files[:30],
            "count": len(files),
        }

    def _extract_host(self, archive: Path, dest: str) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            try:
                with zipfile.ZipFile(archive) as bundle:
                    bundle.extractall(out)
            except zipfile.BadZipFile as exc:
                raise FileOperationError(f"Bukan zip valid: {archive}") from exc
            self.device.adb_push(f"{out}/.", dest)

    def list_files(self, remote: str, limit: int = 500) -> list[str]:
        code, output = self._shell(
            f"find {_q(remote)} -type f 2>/dev/null | head -{limit}"
        )
        if code != 0:
            return []
        return [line.strip() for line in output.splitlines() if line.strip()]

    # --------------------------------------------------------------- zarchiver
    def open_in_zarchiver(self, remote_path: str) -> dict:
        if not remote_path.startswith("/"):
            raise FileOperationError("Path ZArchiver harus absolut di device.")
        code, output = self._shell(f"ls -l {_q(remote_path)}")
        if code != 0:
            raise FileOperationError(f"File tidak ada di device: {output}")
        self.device.shell(
            "am start -n ru.zdevs.zarchiver/.ZArchiver "
            f"-a android.intent.action.VIEW -d file://{remote_path}"
        )
        time.sleep(1.5)
        current = self.device.current_app()
        return {
            "path": remote_path,
            "package": current["package"],
            "activity": current["activity"],
            "opened": current["package"] == "ru.zdevs.zarchiver",
        }

    # ------------------------------------------------------------------- install
    def install_apk(self, local: str | Path, confirm: bool = False) -> dict:
        self.policy.assert_action("install", {"_confirmed": confirm})
        local = Path(local)
        if not local.exists():
            raise FileOperationError(f"APK tidak ada: {local}")
        proc = subprocess.run(
            ["adb", "-s", self.device.serial, "install", "-r", str(local)],
            capture_output=True,
            text=True,
            timeout=300,
        )
        output = ((proc.stdout or "") + (proc.stderr or "")).strip()
        if proc.returncode != 0 or "Success" not in output:
            raise FileOperationError(f"adb install gagal: {output}")
        return {"apk": str(local), "output": output}
