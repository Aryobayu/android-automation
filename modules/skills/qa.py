"""QA smoke test generik untuk aplikasi apa pun di device nyata."""
from __future__ import annotations

import json
import re
import time

from modules.skills.base import skill


@skill(
    "qa.smoke",
    "Smoke test app: launch, render, swipe, crash scan, verdict",
    '{"package": "app.mihon", "activity": "", "wait": 3}',
)
def qa_smoke(ctx) -> str:
    package = str(ctx.args.get("package") or ctx.args.get("pkg") or "").strip()
    if not package:
        raise ValueError("argumen wajib: --arg package=<package>")
    activity = ctx.args.get("activity") or None
    wait = float(ctx.args.get("wait", 3))

    ctx.device.shell("logcat -c")
    started = time.time()
    ctx.device.stop_app(package)
    ctx.device.open_app(package, activity)
    time.sleep(wait)

    current = ctx.device.current_app()
    launch_ok = current["package"] == package
    ctx.check(
        "Launch",
        launch_ok,
        f"{package} foreground",
        f"foreground={current['package']}",
        [ctx.shot("01_launch")],
    )

    texts = ctx.perception.visible_texts(40)
    render_ok = len(texts) >= 3
    ctx.check(
        "UI render",
        render_ok,
        f"{len(texts)} teks terlihat · contoh: {texts[:4]}",
        f"hanya {len(texts)} teks: {texts}",
        [ctx.shot("02_ui")],
    )

    swipe_ok = True
    swipe_error = ""
    try:
        ctx.actions.swipe("up")
        time.sleep(0.8)
        ctx.actions.swipe("down")
        time.sleep(0.6)
    except Exception as exc:  # noqa: BLE001
        swipe_ok = False
        swipe_error = str(exc)
    ctx.check(
        "Interaksi swipe",
        swipe_ok,
        "swipe naik/turun berhasil",
        swipe_error,
        [ctx.shot("03_after_swipe")],
    )

    try:
        ctx.actions.press("back")
        time.sleep(0.6)
    except Exception:  # noqa: BLE001
        pass

    log = ctx.device.shell("logcat -d -t 800")
    crash = "FATAL EXCEPTION" in log and package in log
    anr = f"ANR in {package}" in log
    ctx.check(
        "Crash / ANR",
        not (crash or anr),
        "tidak ada crash/ANR di logcat",
        f"crash={crash} anr={anr}",
        [ctx.shot("04_final")],
    )

    verdict = launch_ok and render_ok and swipe_ok and not crash and not anr
    ctx.step(
        "Verdict",
        "PASS" if verdict else "FAIL",
        "SMOKE PASS — layak lanjut ke regresi"
        if verdict
        else "SMOKE FAIL — perlu investigasi sebelum rilis",
    )

    try:
        ctx.device.stop_app(package)
    except Exception:  # noqa: BLE001
        pass

    return json.dumps(
        {
            "package": package,
            "verdict": "PASS" if verdict else "FAIL",
            "elapsed_seconds": round(time.time() - started, 1),
            "text_count": len(texts),
            "crash": crash,
            "anr": anr,
        },
        ensure_ascii=False,
    )


@skill(
    "qa.logcat",
    "Scan logcat untuk crash/ANR package tanpa membuka ulang app",
    '{"package": "app.mihon", "lines": 800}',
)
def qa_logcat(ctx) -> str:
    package = str(ctx.args.get("package") or ctx.args.get("pkg") or "").strip()
    if not package:
        raise ValueError("argumen wajib: --arg package=<package>")
    lines = max(100, min(int(ctx.args.get("lines", 800)), 5000))
    log = ctx.device.shell(f"logcat -d -t {lines}")
    crash = "FATAL EXCEPTION" in log and package in log
    anr = f"ANR in {package}" in log
    ctx.check(
        "Crash / ANR",
        not (crash or anr),
        "tidak ada crash/ANR di logcat",
        f"crash={crash} anr={anr}",
        [ctx.shot("logcat_final")],
    )
    return json.dumps(
        {"package": package, "crash": crash, "anr": anr, "lines": lines},
        ensure_ascii=False,
    )
