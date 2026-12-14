"""Skills demo: tur Setelan dan kalkulator 7x8."""
from __future__ import annotations

import time

from modules.skills.base import skill


@skill(
    "demo.settings_tour",
    "Tur Setelan: buka, cek Baterai, cek Jaringan & internet, kembali",
    "{}",
)
def demo_settings_tour(ctx) -> str:
    ctx.device.open_app("com.android.settings", ".Settings")
    time.sleep(1.2)

    opened = ctx.perception.exists_text("Setelan")
    ctx.check(
        "Setelan terbuka",
        opened,
        "halaman utama Setelan terdeteksi",
        "teks 'Setelan' tidak ditemukan",
        [ctx.shot("01_settings")],
    )
    if not opened:
        return "settings_not_opened"

    # Baterai
    ctx.actions.tap_text("Baterai")
    time.sleep(1.0)
    texts = ctx.perception.visible_texts(40)
    battery_page = any("penggunaan baterai" in t.lower() for t in texts) or any(
        "%" in t for t in texts
    )
    ctx.check(
        "Halaman Baterai",
        battery_page,
        f"{len(texts)} teks · contoh: {texts[:4]}",
        f"isi layar: {texts[:6]}",
        [ctx.shot("02_battery")],
    )

    ctx.actions.press("back")
    time.sleep(0.8)

    # Jaringan & internet
    try:
        ctx.actions.tap_text("Jaringan & internet")
        time.sleep(1.0)
        texts = ctx.perception.visible_texts(40)
        network_page = any("wi" in t.lower() or "internet" in t.lower() for t in texts)
        ctx.check(
            "Halaman Jaringan",
            network_page,
            f"{len(texts)} teks · contoh: {texts[:4]}",
            f"isi layar: {texts[:6]}",
            [ctx.shot("03_network")],
        )
    except Exception as exc:  # noqa: BLE001 - selector bisa berubah antar versi
        ctx.step("Halaman Jaringan", "FAIL", f"tidak bisa membuka: {exc}", [ctx.shot("03_network_fail")])

    ctx.actions.press("back")
    time.sleep(0.6)
    ctx.device.wake()
    shot = ctx.shot("04_home")
    ctx.step("Kembali ke home", "PASS", "", [shot])
    return "ok"


@skill("demo.calculator", "Hitung 7 x 8 di kalkulator dan verifikasi hasil = 56", "{}")
def demo_calculator(ctx) -> str:
    ctx.device.open_app("com.miui.calculator", ".cal.CalculatorActivity")
    time.sleep(1.0)

    ctx.actions.tap_text("7")
    ctx.actions.tap_desc("perkalian")
    ctx.actions.tap_text("8")
    ctx.actions.tap_desc("sama dengan")
    time.sleep(0.7)

    info = ctx.actions.element_info("com.miui.calculator:id/result")
    value = info.get("text") or info.get("contentDescription") or ""
    ctx.check(
        "Hasil 7 x 8 = 56",
        "56" in value,
        f"nilai terbaca: {value!r}",
        f"nilai terbaca: {value!r}",
        [ctx.shot("calculator_result")],
    )
    ctx.device.wake()
    return value


@skill(
    "demo.reel",
    "Rekam video demo: kalkulator 7x8 lalu tur Baterai Setelan",
    '{"seconds": 22}',
)
def demo_reel(ctx) -> str:
    """Video portofolio: satu take, agent mengoperasikan HP sendiri."""
    seconds = int(ctx.args.get("seconds", 22))
    remote = "/sdcard/deeps_agent_reel.mp4"
    proc = ctx.device.start_record(seconds, remote)

    try:
        time.sleep(1.0)
        ctx.device.open_app("com.miui.calculator", ".cal.CalculatorActivity")
        time.sleep(1.2)
        ctx.actions.tap_text("7")
        ctx.actions.tap_desc("perkalian")
        ctx.actions.tap_text("8")
        ctx.actions.tap_desc("sama dengan")
        time.sleep(2.0)
        calc_value = ctx.actions.get_text("com.miui.calculator:id/result")
        ctx.step("Rekam: kalkulator", "PASS", calc_value)

        ctx.device.open_app("com.android.settings", ".Settings")
        time.sleep(1.5)
        ctx.actions.tap_text("Baterai")
        time.sleep(2.0)
        battery_texts = ctx.perception.visible_texts(20)
        ctx.step("Rekam: baterai", "PASS", f"{len(battery_texts)} teks")

        ctx.actions.press("back")
        time.sleep(0.6)
        ctx.device.wake()
        time.sleep(0.6)
    finally:
        dest = ctx.run_dir / "artifacts" / "showcase.mp4"
        ctx.device.finish_record(proc, remote, dest)

    rel = str(dest.relative_to(ctx.run_dir))
    ctx.step(
        "Video demo",
        "PASS",
        f"{seconds}s · {dest.stat().st_size / 1_000_000:.1f} MB",
        [rel],
    )
    return rel
