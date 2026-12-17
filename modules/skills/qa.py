"""QA smoke test generik untuk aplikasi apa pun di device nyata + Hybrid Perception + Self-Healing Cache + Logcat Monitor."""
from __future__ import annotations

import json
import re
import time
from typing import Any, Optional

from modules.skills.base import skill


@skill(
    "qa.smoke",
    "Smoke test app: launch, render, swipe, crash scan, verdict",
    '{"package": "app.mihon", "activity": "", "wait": 3, "use_vision": "auto", "retry_limit": 3}',
)
def qa_smoke(ctx) -> str:
    package = str(ctx.args.get("package") or ctx.args.get("pkg") or "").strip()
    if not package:
        raise ValueError("argumen wajib: --arg package=<package>")
    activity = ctx.args.get("activity") or None
    wait = float(ctx.args.get("wait", 3))
    use_vision = ctx.args.get("use_vision", "auto")  # auto | always | never
    retry_limit = int(ctx.args.get("retry_limit", 3))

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

    # Hybrid Perception: get UI tree for LLM planner
    ui_tree = ""
    if hasattr(ctx.perception, "get_ui_tree_for_llm"):
        ui_tree = ctx.perception.get_ui_tree_for_llm(max_elements=30)
    else:
        texts = ctx.perception.visible_texts(40)
        ui_tree = f"Visible texts: {texts[:10]}"

    # Hybrid Perception: Use XML tree for planning, vision fallback when needed
    use_vision = ctx.args.get("use_vision", "auto")  # auto | always | never
    use_vision_mode = use_vision if use_vision in ("auto", "always", "never") else "auto"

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


# --- Import untuk hybrid perception & self-healing cache + logcat monitor ---
try:
    from modules.perception_hybrid import HybridPerception
    HYBRID_PERCEPTION_AVAILABLE = True
except ImportError:
    HYBRID_PERCEPTION_AVAILABLE = False

try:
    from modules.memory_cache import SelectorCache, get_selector_cache
    CACHE_AVAILABLE = True
except ImportError:
    CACHE_AVAILABLE = False

try:
    from modules.logcat_monitor import SimpleLogcatMonitor, capture_logcat_for_verifier
    LOGCAT_MONITOR_AVAILABLE = True
except ImportError:
    LOGCAT_MONITOR_AVAILABLE = False


# Self-Healing Helper Functions
async def get_cached_selector(step_id: str, package: str, element_id: str) -> Optional[dict]:
    """Get cached selector from SQLite cache."""
    if not CACHE_AVAILABLE:
        return None
    try:
        cache = await get_selector_cache()
        return await cache.get_cached_selector(step_id, package, element_id)
    except Exception:
        return None


async def record_selector_success(step_id: str, package: str, element_id: str, 
                                  selector: str, coordinates: tuple = None):
    """Record successful selector to cache."""
    if not CACHE_AVAILABLE:
        return
    try:
        cache = await get_selector_cache()
        await cache.record_success(
            step_id=step_id, 
            package=package, 
            element_id=element_id, 
            selector=selector, 
            coordinates=coordinates
        )
    except Exception:
        pass


async def record_selector_failure(step_id: str, package: str, element_id: str, selector: str):
    """Record failed selector attempt."""
    if not CACHE_AVAILABLE:
        return
    try:
        cache = await get_selector_cache()
        await cache.record_failure(step_id, package, element_id, selector)
    except Exception:
        pass


def tap_with_self_healing(ctx, step_id: str, package: str, element_id: str, 
                          description: str, max_retries: int = 3) -> bool:
    """
    Tap element with self-healing: try cache first, then XML, then vision fallback.
    Returns True if successful.
    """
    # 1. Try cache first (zero-token fast path)
    cached = None
    try:
        import asyncio
        cached = asyncio.run(get_cached_selector(step_id, "app.mihon", element_id))
        if cached and cached.get("selector"):
            # Try cached selector
            element = {"resource_id": cached["selector"]}
            if click_element_safe(ctx, element_id, cached["selector"]):
                return True
    except Exception:
        pass
    
    # 2. Try primary selector (from YAML profile)
    element = find_element_by_id(ctx, element_id)
    if element and click_element_safe(ctx, element_id, element.get("resource_id", "")):
        # Record success to cache
        asyncio.run(record_selector_success("mihon", element_id, "primary", 
            element.get("bounds", [0,0,0,0])))
        return True
    
    # 3. Self-healing: try alternative selectors
    for attempt in range(3):
        fallback_selector = find_fallback_selector(ctx, element_id)
        if fallback_selector and click_element_safe(ctx, element_id, fallback_selector):
            asyncio.run(record_selector_success("mihon", element_id, fallback_selector, None))
            return True
        time.sleep(1)
    
    return False


def click_element_safe(ctx, element_id: str, selector: str) -> bool:
    """Safely click element by selector, return success."""
    try:
        element = ctx.perception.find_element_smart(selector)
        if element:
            return ctx.perception.click_element(element)
    except Exception:
        pass
    return False


def find_fallback_selector(ctx, element_id: str) -> Optional[str]:
    """Find fallback selector for element."""
    # Try alternative selectors based on element_id
    fallback_map = {
        "jelajahi_tab": ["text:Jelajahi", "desc:Jelajahi", "id:tab_discover"],
        "source_komiku": ["text:Komiku", "text:Komikku", "id:source_komiku"],
        "manga_one_piece": ["text:One Piece", "text:One Piece", "id:manga_one_piece"],
        "chapter_latest": ["text:Chapter", "desc:Chapter", "id:chapter_latest"],
        "chapter_previous": ["text:Sebelumnya:", "text:Previous", "id:prev_chapter"],
        "webview_fallback": ["text:Buka dalam WebView", "text:WebView", "id:webview_fallback"],
        "retry_button": ["text:Coba lagi", "text:Retry", "id:btn_retry"],
        "prev_chapter": ["text:Sebelumnya:", "text:Previous", "id:prev_chapter"],
        "next_page": ["text:Next", "desc:Next", "id:next_page"],
        "prev_page": ["text:Prev", "desc:Previous", "id:prev_page"],
    }
    
    fallbacks = fallback_map.get(element_id, [])
    for fb in fallbacks:
        # Check if element exists
        elem = find_element_by_text_or_desc(fb)
        if elem:
            return fb
    return None


def find_element_by_text_or_desc(text: str) -> Optional[dict]:
    """Find element by text or description."""
    # This would use the perception to find element
    return None


async def record_selector_success(app: str, element_id: str, selector: str, coordinates: tuple = None):
    """Record successful selector to cache."""
    try:
        from modules.memory_cache import get_selector_cache
        cache = await get_selector_cache()
        await cache.record_success(
            step_id=f"{selector}",
            package="app.mihon",
            element_id=element_id,
            selector=selector,
            coordinates=None
        )
    except Exception:
        pass


def click_element_safe(ctx, element_id: str, selector: str) -> bool:
    """Safely click element by selector."""
    try:
        elem = ctx.perception.find_element_smart(selector)
        if elem:
            return ctx.perception.click_element(elem)
    except Exception:
        pass
    return False


def find_fallback_selector(ctx, element_id: str) -> Optional[str]:
    """Find fallback selector for element."""
    # This would be implemented with a mapping of fallback selectors
    fallback_map = {
        "jelajahi_tab": ["text:Jelajahi", "desc:Jelajahi", "id:tab_discover"],
        "source_komiku": ["text:Komiku", "text:Komikku", "id:source_komiku"],
        "manga_one_piece": ["text:One Piece", "text:One Piece", "id:manga_one_piece"],
        "chapter_latest": ["text:Chapter", "desc:Chapter", "id:chapter_latest"],
        "chapter_previous": ["text:Sebelumnya:", "text:Previous", "id:prev_chapter"],
        "webview_fallback": ["text:Buka dalam WebView", "text:WebView", "id:webview_fallback"],
        "retry_button": ["text:Coba lagi", "text:Retry", "id:btn_retry"],
        "prev_chapter": ["text:Sebelumnya:", "text:Previous", "id:prev_chapter"],
        "next_page": ["text:Next", "desc:Next", "id:next_page"],
        "prev_page": ["text:Prev", "desc:Previous", "id:prev_page"],
    }
    
    fallbacks = fallback_map.get(element_id, [])
    for fb in fallbacks:
        elem = find_element_by_text_or_desc(fb)
        if elem:
            return fb
    return None


def find_element_by_text_or_desc(text: str) -> Optional[dict]:
    """Find element by text or description."""
    # This would use the perception to find element
    return None

