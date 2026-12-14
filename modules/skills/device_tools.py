"""Skills: file di device, ZArchiver, dan eksekusi Termux."""
from __future__ import annotations

import json
from pathlib import Path

from modules.files import DeviceFiles
from modules.skills.base import skill
from modules.termux import TermuxRunner


def _local_path(ctx, value: str) -> Path:
    path = Path(value)
    if not path.is_absolute() and not path.exists():
        candidate = Path(ctx.cfg["_root"]) / path
        if candidate.exists():
            return candidate
    return path


@skill(
    "files.extract",
    "Ekstrak zip di device (unzip sistem, fallback host)",
    '{"archive": "bundle.zip", "dest": "/sdcard/agent/files/out"}',
)
def files_extract(ctx) -> str:
    archive = str(ctx.args.get("archive") or "").strip()
    if not archive:
        raise ValueError("argumen wajib: --arg archive=<file.zip>")
    dest = ctx.args.get("dest") or None
    engine = str(ctx.args.get("engine", "auto"))
    files = DeviceFiles(ctx.device, ctx.cfg)
    result = files.extract(_local_path(ctx, archive), dest=dest, engine=engine)
    ctx.step(
        "Ekstrak arsip",
        "PASS",
        f"{result['count']} file · engine={result['engine']} · {result['dest']}",
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


@skill(
    "files.zarchiver",
    "Buka arsip di ZArchiver untuk inspeksi visual",
    '{"path": "/sdcard/Download/bundle.zip"}',
)
def files_zarchiver(ctx) -> str:
    value = str(ctx.args.get("path") or ctx.args.get("archive") or "").strip()
    if not value:
        raise ValueError("argumen wajib: --arg path=/sdcard/...")
    files = DeviceFiles(ctx.device, ctx.cfg)
    remote = value
    if not value.startswith("/"):
        remote = files.push(_local_path(ctx, value))
    result = files.open_in_zarchiver(remote)
    ctx.step(
        "Buka ZArchiver",
        "PASS" if result["opened"] else "WARN",
        f"{remote} · foreground={result['package']}",
        [ctx.shot("zarchiver")],
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


@skill(
    "termux.run",
    "Jalankan perintah shell di Termux (di dalam HP)",
    '{"command": "echo halo && uname -a", "timeout": 60}',
)
def termux_run(ctx) -> str:
    command = str(ctx.args.get("command") or "").strip()
    if not command:
        raise ValueError("argumen wajib: --arg command='<perintah>'")
    timeout = float(ctx.args.get("timeout", 90))
    runner = TermuxRunner(ctx.device, ctx.cfg)
    result = runner.run(command, timeout=timeout)
    status = "PASS" if result["status"] == 0 else "FAIL"
    evidence = []
    if result["status"] != 0:
        evidence = [ctx.shot("termux_error")]
    ctx.step(
        "Termux",
        status,
        f"exit={result['status']} · {result['elapsed_seconds']}s · "
        f"{command[:80]}",
        evidence,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)
