"""Skills: baca halaman web lewat Chrome HP (CDP)."""
from __future__ import annotations

import json
from pathlib import Path

from modules.browser import ChromeBrowser
from modules.skills.base import skill


def _browser(ctx) -> ChromeBrowser:
    return ChromeBrowser(ctx.device, ctx.cfg)


def _shot(ctx, browser: ChromeBrowser, name: str) -> str:
    path = Path(ctx.run_dir) / "screenshots" / f"{name}.png"
    browser.screenshot(path)
    return str(path.relative_to(ctx.run_dir))


@skill(
    "web.open",
    "Buka URL di Chrome HP dan ambil screenshot",
    '{"url": "https://example.com"}',
)
def web_open(ctx) -> str:
    url = str(ctx.args.get("url") or "").strip()
    if not url:
        raise ValueError("argumen wajib: --arg url=https://...")
    browser = _browser(ctx)
    try:
        meta = browser.navigate(url)
        shot = _shot(ctx, browser, "web_open")
        status = "FAIL" if meta.get("challenge") else "PASS"
        detail = f"{meta.get('title') or '-'} · {meta.get('url')}"
        if meta.get("challenge"):
            detail += f" · challenge: {meta['challenge']} (serahkan ke manusia)"
        ctx.step("Buka halaman", status, detail, [shot])
        return json.dumps({**meta, "screenshot": shot}, ensure_ascii=False, indent=2)
    finally:
        browser.close()


@skill(
    "web.read",
    "Baca teks halaman di Chrome HP (untuk riset/lead)",
    '{"url": "https://...", "max_chars": 4000}',
)
def web_read(ctx) -> str:
    url = str(ctx.args.get("url") or "").strip()
    if not url:
        raise ValueError("argumen wajib: --arg url=https://...")
    max_chars = int(ctx.args.get("max_chars", 4000))
    browser = _browser(ctx)
    try:
        meta = browser.navigate(url)
        text = browser.text(max_chars)
        shot = ""
        if bool(ctx.args.get("screenshot", True)):
            shot = _shot(ctx, browser, "web_read")
        status = "FAIL" if meta.get("challenge") else "PASS"
        detail = f"{meta.get('title') or '-'} · {len(text)} chars"
        if meta.get("challenge"):
            detail += f" · challenge: {meta['challenge']} (serahkan ke manusia)"
        ctx.step("Baca halaman", status, detail, [shot] if shot else [])
        return json.dumps(
            {**meta, "text": text, "screenshot": shot},
            ensure_ascii=False,
            indent=2,
        )
    finally:
        browser.close()


@skill(
    "web.shot",
    "Screenshot halaman web dari Chrome HP",
    '{"url": "https://example.com"}',
)
def web_shot(ctx) -> str:
    url = str(ctx.args.get("url") or "").strip()
    if not url:
        raise ValueError("argumen wajib: --arg url=https://...")
    browser = _browser(ctx)
    try:
        meta = browser.navigate(url)
        shot = _shot(ctx, browser, "web_shot")
        status = "FAIL" if meta.get("challenge") else "PASS"
        ctx.step("Screenshot web", status, meta.get("title", ""), [shot])
        return json.dumps({**meta, "screenshot": shot}, ensure_ascii=False, indent=2)
    finally:
        browser.close()
