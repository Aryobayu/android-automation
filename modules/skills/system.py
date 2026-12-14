"""Skills: health, screenshot, rekam layar, notifikasi."""
from __future__ import annotations

import json
import time

from modules.skills.base import skill


@skill(
    "system.health",
    "Cek baterai, storage, IP, uptime, dan status layar",
    "{}",
)
def system_health(ctx) -> str:
    health = ctx.device.health()
    ctx.report.set_meta(device=health.as_dict())
    want_shot = bool(ctx.args.get("screenshot", True))
    evidence = [ctx.shot("current_screen")] if want_shot else []
    ctx.step(
        "Device health",
        "INFO",
        f"{health.model} · Android {health.android} (API {health.sdk}) · "
        f"baterai {health.battery_level}% {health.battery_status} "
        f"({health.battery_temp_c}°C) · storage {health.storage_free} free "
        f"({health.storage_percent} terpakai) · IP {health.ip} · "
        f"uptime {health.uptime_hours} jam · layar {'on' if health.screen_on else 'off'}",
        evidence,
    )
    return json.dumps(health.as_dict(), ensure_ascii=False, indent=2)


@skill("system.screenshot", "Ambil screenshot layar saat ini", "{}")
def system_screenshot(ctx) -> str:
    rel = ctx.shot("screenshot")
    ctx.step("Screenshot", "PASS", rel, [rel])
    return rel


@skill("system.record", "Rekam layar selama N detik", '{"seconds": 10}')
def system_record(ctx) -> str:
    seconds = int(ctx.args.get("seconds", 10))
    dest = ctx.run_dir / "artifacts" / "screenrecord.mp4"
    ctx.device.record(seconds, dest)
    rel = str(dest.relative_to(ctx.run_dir))
    ctx.step(
        "Rekam layar",
        "PASS",
        f"{seconds}s · {dest.stat().st_size / 1_000_000:.1f} MB",
        [rel],
    )
    return rel


@skill("system.notifications", "Ringkas notifikasi aktif per aplikasi", "{}")
def system_notifications(ctx) -> str:
    items = ctx.device.notifications()
    ctx.device.d.open_notification()
    time.sleep(1)
    shot = ctx.shot("notification_shade")
    ctx.device.d.press("back")
    summary = ", ".join(f"{i['package']} ({i['count']})" for i in items[:10]) or "kosong"
    ctx.step("Notifikasi", "INFO", summary, [shot])
    return json.dumps(items, ensure_ascii=False, indent=2)


@skill("system.home", "Bangunkan layar dan kembali ke home", "{}")
def system_home(ctx) -> str:
    ctx.device.wake()
    time.sleep(0.5)
    shot = ctx.shot("home")
    current = ctx.device.current_app()
    ctx.step("Home", "PASS", f"foreground={current['package']}", [shot])
    return current["package"]
