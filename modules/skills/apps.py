"""Skills: aplikasi (list, open, stop, info)."""
from __future__ import annotations

import json
import time

from modules.skills.base import skill


@skill("apps.list", "Daftar aplikasi third-party yang terpasang", "{}")
def apps_list(ctx) -> str:
    apps = ctx.device.apps()
    ctx.step(
        "Daftar aplikasi",
        "INFO",
        f"{len(apps)} aplikasi third-party terpasang",
        [ctx.shot("apps_current_screen")],
    )
    return json.dumps(apps, ensure_ascii=False, indent=2)


@skill(
    "apps.open",
    "Buka aplikasi berdasarkan package (dan activity opsional)",
    '{"package": "com.android.settings", "activity": ".Settings"}',
)
def apps_open(ctx) -> str:
    package = str(ctx.args.get("package") or ctx.args.get("pkg") or "").strip()
    if not package:
        raise ValueError("argumen wajib: --arg package=<package>")
    activity = ctx.args.get("activity") or None
    ctx.device.open_app(package, activity)
    time.sleep(0.8)
    current = ctx.device.current_app()
    ok = current["package"] == package
    ctx.check(
        "Buka aplikasi",
        ok,
        f"{package} foreground",
        f"foreground={current['package']}",
        [ctx.shot("opened_app")],
    )
    return json.dumps(current, ensure_ascii=False)


@skill(
    "apps.stop",
    "Hentikan aplikasi",
    '{"package": "com.android.settings"}',
)
def apps_stop(ctx) -> str:
    package = str(ctx.args.get("package") or ctx.args.get("pkg") or "").strip()
    if not package:
        raise ValueError("argumen wajib: --arg package=<package>")
    ctx.device.stop_app(package)
    ctx.step("Stop aplikasi", "PASS", package)
    return package


@skill(
    "apps.info",
    "Info versi dan waktu instal aplikasi",
    '{"package": "com.android.settings"}',
)
def apps_info(ctx) -> str:
    package = str(ctx.args.get("package") or ctx.args.get("pkg") or "").strip()
    if not package:
        raise ValueError("argumen wajib: --arg package=<package>")
    raw = ctx.device.shell(
        f"dumpsys package {package} | "
        "grep -E 'versionName|firstInstallTime|lastUpdateTime' | head -6"
    )
    ctx.step("Info aplikasi", "INFO", raw or f"{package} tidak ditemukan")
    return raw
