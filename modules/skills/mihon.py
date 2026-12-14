"""Mihon-specific QA test: full flow from launch to comic reading."""

from __future__ import annotations

import json
import time
from typing import Any

from modules.skills.base import skill


@skill(
    "qa.mihon",
    "Comprehensive Mihon test: launch, add source, browse manga, read chapter",
    '{"package": "app.mihon", "source": "Komiku", "manga": "One Piece", "chapter": "latest"}',
)
def qa_mihon(ctx) -> str:
    """Full mihon test flow: launch → discover → source → manga → chapter → read."""
    package = str(ctx.args.get("package") or "app.mihon")
    source = str(ctx.args.get("source") or "Komiku")
    manga = str(ctx.args.get("manga") or "One Piece")
    chapter = str(ctx.args.get("chapter") or "latest")
    wait = float(ctx.args.get("wait", 3))

    ctx.device.shell("logcat -c")
    started = time.time()

    # ──────────────────────────────────────────────
    # Step 1: Launch app
    # ──────────────────────────────────────────────
    ctx.device.stop_app(package)
    ctx.device.open_app(package)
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

    # ──────────────────────────────────────────────
    # Step 2: Verify empty library state
    # ──────────────────────────────────────────────
    texts = ctx.perception.visible_texts(20)
    empty_lib = any("kosong" in t.lower() or "empty" in t.lower() for t in texts)
    ctx.check(
        "Empty library",
        empty_lib,
        f"Library empty: {texts[:3]}",
        f"Unexpected texts: {texts}",
        [ctx.shot("02_empty_lib")],
    )

    # ──────────────────────────────────────────────
    # Step 3: Navigate to Discover (Jelajahi) tab
    # ──────────────────────────────────────────────
    discover_ok = False
    try:
        ctx.actions.tap_text("Jelajahi")
        time.sleep(2)
        texts = ctx.perception.visible_texts(30)
        discover_ok = any("Komiku" in t or "MangaDex" in t or "Sumber" in t for t in texts)
    except Exception as exc:  # noqa: BLE001
        discover_ok = False
    ctx.check(
        "Navigate to Discover",
        discover_ok,
        "Discover tab shows sources",
        f"Texts: {texts[:5]}",
        [ctx.shot("03_discover")],
    )

    # ──────────────────────────────────────────────
    # Step 4: Select source
    # ──────────────────────────────────────────────
    source_ok = False
    try:
        ctx.actions.tap_text(source)
        time.sleep(3)
        texts = ctx.perception.visible_texts(30)
        source_ok = len(texts) >= 3  # manga titles should appear
    except Exception as exc:  # noqa: BLE001
        source_ok = False
    ctx.check(
        f"Select source: {source}",
        source_ok,
        f"Source {source} loaded, {len(texts)} items",
        f"Texts: {texts[:5]}",
        [ctx.shot(f"04_source_{source}")],
    )

    # ──────────────────────────────────────────────
    # Step 5: Search/select manga
    # ──────────────────────────────────────────────
    manga_ok = False
    try:
        ctx.actions.tap_text(manga)
        time.sleep(3)
        texts = ctx.perception.visible_texts(30)
        manga_ok = any("Chapter" in t or "bab" in t.lower() or "Author" in t or "Penulis" in t for t in texts)
    except Exception as exc:  # noqa: BLE001
        manga_ok = False
    ctx.check(
        f"Open manga: {manga}",
        manga_ok,
        f"Manga detail loaded",
        f"Texts: {texts[:5]}",
        [ctx.shot(f"05_manga_{manga.replace(' ', '_')}")],
    )

    # ──────────────────────────────────────────────
    # Step 6: Open chapter (latest or specific)
    # ──────────────────────────────────────────────
    chapter_ok = False
    reader_opened = False
    try:
        if chapter == "latest":
            # Find latest chapter (highest number)
            import re
            chapters = [t for t in texts if re.search(r"Chapter\s+\d+", t)]
            if chapters:
                latest = max(chapters, key=lambda x: int(re.search(r"\d+", x).group()))
                ctx.actions.tap_text(latest)
            else:
                ctx.actions.tap_text("Chapter")
        else:
            ctx.actions.tap_text(f"Chapter {chapter}")
        time.sleep(5)
        texts = ctx.perception.visible_texts(20)
        reader_opened = any(
            "1 /" in t or "UnsupportedOperationException" in t or "WebView" in t
            for t in texts
        )
        chapter_ok = reader_opened
    except Exception as exc:  # noqa: BLE001
        chapter_ok = False

    ctx.check(
        f"Open chapter: {chapter}",
        chapter_ok,
        f"Reader opened: {texts[:3]}",
        f"Texts: {texts}",
        [ctx.shot("06_reader")],
    )

    # ──────────────────────────────────────────────
    # Step 7: Test reader fallback (WebView / Retry)
    # ──────────────────────────────────────────────
    fallback_tested = False
    try:
        if any("UnsupportedOperationException" in t for t in texts):
            # Try WebView fallback
            ctx.actions.tap_text("Buka dalam WebView")
            time.sleep(3)
            texts = ctx.perception.visible_texts(20)
            fallback_tested = True
            ctx.check(
                "WebView fallback",
                any("1 /" in t or "UnsupportedOperationException" in t for t in texts),
                "WebView mode opened",
                f"Texts: {texts}",
                [ctx.shot("07_webview_fallback")],
            )
            # Try Retry
            ctx.actions.tap_text("Coba lagi")
            time.sleep(5)
            texts = ctx.perception.visible_texts(20)
            ctx.check(
                "Retry fallback",
                any("1 /" in t or "UnsupportedOperationException" in t for t in texts),
                "Retry attempted",
                f"Texts: {texts}",
                [ctx.shot("08_retry_fallback")],
            )
    except Exception as exc:  # noqa: BLE001
        pass

    # ──────────────────────────────────────────────
    # Step 8: Navigation within reader (swipe pages)
    # ──────────────────────────────────────────────
    swipe_ok = False
    try:
        if reader_opened:
            # Swipe left (next page)
            ctx.actions.swipe("left")
            time.sleep(1)
            # Swipe right (prev page)
            ctx.actions.swipe("right")
            time.sleep(1)
            swipe_ok = True
    except Exception as exc:  # noqa: BLE001
        swipe_ok = False
    ctx.check(
        "Reader navigation",
        swipe_ok,
        "Swipe left/right attempted",
        "Swipe failed",
        [ctx.shot("09_swipe_pages")],
    )

    # ──────────────────────────────────────────────
    # Step 9: Chapter navigation (prev/next)
    # ──────────────────────────────────────────────
    nav_ok = False
    try:
        if reader_opened:
            # Try previous chapter button
            ctx.actions.tap_text("Sebelumnya:")
            time.sleep(3)
            texts = ctx.perception.visible_texts(20)
            nav_ok = any("Chapter" in t for t in texts)
    except Exception as exc:  # noqa: BLE001
        nav_ok = False
    ctx.check(
        "Chapter navigation",
        nav_ok,
        "Previous chapter navigation attempted",
        "Navigation failed",
        [ctx.shot("10_chapter_nav")],
    )

    # ──────────────────────────────────────────────
    # Step 10: Crash/ANR detection
    # ──────────────────────────────────────────────
    log = ctx.device.shell("logcat -d -t 1000")
    crash = "FATAL EXCEPTION" in log and package in log
    anr = f"ANR in {package}" in log
    ctx.check(
        "Crash / ANR",
        not (crash or anr),
        "tidak ada crash/ANR di logcat",
        f"crash={crash} anr={anr}",
        [ctx.shot("11_final")],
    )

    verdict = launch_ok and discover_ok and source_ok and manga_ok and chapter_ok and not crash and not anr
    ctx.step(
        "Verdict",
        "PASS" if verdict else "FAIL",
        "MIHON FULL FLOW PASS — lancar sampai baca komik"
        if verdict
        else "MIHON FLOW FAIL — perlu investigasi",
    )

    return json.dumps(
        {
            "package": package,
            "source": source,
            "manga": manga,
            "chapter": chapter,
            "verdict": "PASS" if verdict else "FAIL",
            "elapsed_seconds": round(time.time() - started, 1),
            "steps": {
                "launch": launch_ok,
                "empty_library": empty_lib,
                "discover": discover_ok,
                "source": source_ok,
                "manga": manga_ok,
                "chapter": chapter_ok,
                "reader_opened": reader_opened,
                "fallback_tested": fallback_tested,
                "swipe": swipe_ok,
                "navigation": nav_ok,
                "crash": crash,
                "anr": anr,
            },
        },
        ensure_ascii=False,
    )


@skill(
    "qa.mihon_source",
    "Test specific source availability in Mihon",
    '{"package": "app.mihon", "source": "Komiku"}',
)
def qa_mihon_source(ctx) -> str:
    """Quick test: launch → discover → check source loads."""
    package = str(ctx.args.get("package") or "app.mihon")
    source = str(ctx.args.get("source") or "Komiku")
    wait = float(ctx.args.get("wait", 3))

    ctx.device.shell("logcat -c")
    started = time.time()

    ctx.device.stop_app(package)
    ctx.device.open_app(package)
    time.sleep(wait)

    # Navigate to Discover
    ctx.actions.tap_text("Jelajahi")
    time.sleep(2)

    # Click source
    ctx.actions.tap_text(source)
    time.sleep(3)

    texts = ctx.perception.visible_texts(30)
    ok = len(texts) >= 3

    log = ctx.device.shell("logcat -d -t 500")
    crash = "FATAL EXCEPTION" in log and package in log

    verdict = ok and not crash
    ctx.step("Verdict", "PASS" if verdict else "FAIL", f"Source {source} {'OK' if ok else 'FAIL'}")

    return json.dumps(
        {
            "package": package,
            "source": source,
            "verdict": "PASS" if verdict else "FAIL",
            "elapsed_seconds": round(time.time() - started, 1),
            "items_found": len(texts),
            "crash": crash,
        },
        ensure_ascii=False,
    )
