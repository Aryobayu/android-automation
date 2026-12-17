"""Advanced Chrome automation skills for mobile-qa-agent."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from modules.skills.base import skill
from modules.chrome_advanced import AdvancedChromeBrowser, make_chrome_advanced


@skill(
    "chrome.navigate",
    "Buka URL di Chrome HP dan ambil konten",
    '{"url": "https://example.com", "max_chars": 5000, "screenshot": "shots/page.png"}',
)
def chrome_navigate(ctx) -> str:
    url = str(ctx.args.get("url") or "").strip()
    if not url:
        raise ValueError("argumen wajib: --arg url=<URL>")
    max_chars = int(ctx.args.get("max_chars", 5000))
    screenshot = ctx.args.get("screenshot")
    
    browser = make_chrome_advanced(ctx.device, ctx.cfg)
    try:
        with browser:
            result = browser.navigate(url)
            text = browser.text(max_chars)
            shot = ""
            if screenshot:
                shot = str(browser.screenshot(screenshot))
        return json.dumps({
            "url": result.url,
            "title": result.title,
            "ready": result.ready_state,
            "challenge": result.challenge,
            "text": text,
            "screenshot": shot,
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e), "url": url}, ensure_ascii=False)


@skill(
    "chrome.search",
    "Cari di Google lewat Chrome HP",
    '{"query": "android qa tester", "num_results": 10, "page": 0}',
)
def chrome_search(ctx) -> str:
    query = str(ctx.args.get("query") or "").strip()
    if not query:
        raise ValueError("argumen wajib: --arg query=<kata kunci>")
    num_results = int(ctx.args.get("num_results", 10))
    page = int(ctx.args.get("page", 0))
    
    browser = make_chrome_advanced(ctx.device, ctx.cfg)
    try:
        with browser:
            result = browser.google_search(query, num_results, page)
        return json.dumps({
            "query": result.query,
            "engine": result.engine,
            "page": result.page,
            "results": result.results,
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e), "query": query}, ensure_ascii=False)


@skill(
    "chrome.extract",
    "Ekstrak data terstruktur dari halaman (CSS selector, tabel, JSON-LD)",
    '{"url": "https://example.com", "selector": "article", "mode": "articles"}',
)
def chrome_extract(ctx) -> str:
    url = str(ctx.args.get("url") or "").strip()
    if not url:
        raise ValueError("argumen wajib: --arg url=<URL>")
    selector = str(ctx.args.get("selector") or "article")
    mode = str(ctx.args.get("mode") or "articles")  # articles, table, json_ld, links, all
    limit = int(ctx.args.get("limit", 20))
    
    browser = make_chrome_advanced(ctx.device, ctx.cfg)
    try:
        with browser:
            browser.navigate(url)
            if mode == "articles":
                data = browser.extract_articles(selector, limit)
            elif mode == "table":
                data = browser.extract_table(selector)
            elif mode == "json_ld":
                data = browser.extract_json_ld()
            elif mode == "microdata":
                data = browser.extract_microdata()
            elif mode == "links":
                data = browser.links(limit=limit)
            elif mode == "all":
                data = {
                    "articles": browser.extract_articles(selector, limit),
                    "tables": browser.extract_table(selector),
                    "json_ld": browser.extract_json_ld(),
                    "links": browser.links(limit=limit),
                }
            else:
                data = browser.query_selector_all(selector)
        
        return json.dumps({
            "url": url,
            "mode": mode,
            "selector": selector,
            "count": len(data) if isinstance(data, list) else 1,
            "data": data,
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e), "url": url}, ensure_ascii=False)


@skill(
    "chrome.screenshot",
    "Ambil screenshot halaman (full page atau viewport)",
    '{"url": "https://example.com", "path": "shots/page.png", "full_page": true}',
)
def chrome_screenshot(ctx) -> str:
    url = str(ctx.args.get("url") or "").strip()
    if not url:
        raise ValueError("argumen wajib: --arg url=<URL>")
    path = str(ctx.args.get("path") or f"shots/chrome_{int(time.time())}.png")
    full_page = ctx.args.get("full_page", True)
    
    browser = make_chrome_advanced(ctx.device, ctx.cfg)
    try:
        with browser:
            browser.navigate(url)
            shot_path = browser.screenshot(path, full_page=full_page)
        return json.dumps({
            "url": url,
            "screenshot": str(shot_path),
            "full_page": full_page,
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e), "url": url}, ensure_ascii=False)


@skill(
    "chrome.research",
    "Riset multi-step: cari → ekstrak → sintetis",
    '{"topic": "android qa automation trends", "depth": 2, "sources": 5}',
)
def chrome_research(ctx) -> str:
    topic = str(ctx.args.get("topic") or "").strip()
    if not topic:
        raise ValueError("argumen wajib: --arg topic=<topik riset>")
    depth = int(ctx.args.get("depth", 2))
    sources = int(ctx.args.get("sources", 5))
    output = ctx.args.get("output")
    
    browser = make_chrome_advanced(ctx.device, ctx.cfg)
    try:
        with browser:
            result = browser.research(topic, depth=depth, sources=sources)
        
        if output:
            Path(output).parent.mkdir(parents=True, exist_ok=True)
            Path(output).write_text(json.dumps(result, ensure_ascii=False, indent=2))
        
        return json.dumps({
            "topic": result["topic"],
            "depth": result["depth"],
            "sources_analyzed": result["sources_analyzed"],
            "summary": result["summary_stats"],
            "output_file": output or "none",
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e), "topic": topic}, ensure_ascii=False)


@skill(
    "chrome.jobs",
    "Cari & kurasi peluang kerja dari Upwork/Freelancer/LinkedIn",
    '{"keywords": ["android qa", "mobile testing"], "platforms": ["upwork", "freelancer"], "max_per_platform": 10}',
)
def chrome_jobs(ctx) -> str:
    import json as json_module
    
    # Parse keywords - handle both JSON array and comma-separated string
    keywords_raw = ctx.args.get("keywords") or ["android qa"]
    if isinstance(keywords_raw, str):
        try:
            keywords = json_module.loads(keywords_raw)
        except json_module.JSONDecodeError:
            keywords = [k.strip() for k in keywords_raw.split(",")]
    else:
        keywords = keywords_raw
    
    # Parse platforms - handle both JSON array and comma-separated string
    platforms_raw = ctx.args.get("platforms") or ["upwork", "freelancer"]
    if isinstance(platforms_raw, str):
        try:
            platforms = json_module.loads(platforms_raw)
        except json_module.JSONDecodeError:
            platforms = [p.strip() for p in platforms_raw.split(",")]
    else:
        platforms = platforms_raw
    
    max_per = int(ctx.args.get("max_per_platform", 10))
    output = ctx.args.get("output")
    
    # Parse filters
    filters = {}
    if "include_keywords" in ctx.args:
        kw_raw = ctx.args["include_keywords"]
        if isinstance(kw_raw, str):
            try:
                filters["keywords"] = json_module.loads(kw_raw)
            except json_module.JSONDecodeError:
                filters["keywords"] = [k.strip() for k in kw_raw.split(",")]
        else:
            filters["keywords"] = kw_raw
    if "skills" in ctx.args:
        skills_raw = ctx.args["skills"]
        if isinstance(skills_raw, str):
            try:
                filters["skills"] = json_module.loads(skills_raw)
            except json_module.JSONDecodeError:
                filters["skills"] = [s.strip() for s in skills_raw.split(",")]
        else:
            filters["skills"] = skills_raw
    if "exclude" in ctx.args:
        excl_raw = ctx.args["exclude"]
        if isinstance(excl_raw, str):
            try:
                filters["exclude"] = json_module.loads(excl_raw)
            except json_module.JSONDecodeError:
                filters["exclude"] = [e.strip() for e in excl_raw.split(",")]
        else:
            filters["exclude"] = excl_raw
    
    browser = make_chrome_advanced(ctx.device, ctx.cfg)
    try:
        with browser:
            jobs = browser.curate_job_opportunities(
                keywords=keywords,
                platforms=platforms,
                max_per_platform=max_per,
                filters=filters
            )
        
        if output:
            browser.export_jobs_to_markdown(jobs, output)
        
        return json.dumps({
            "total_found": len(jobs),
            "platforms": platforms,
            "keywords": keywords,
            "top_jobs": jobs[:5],
            "output_file": output or "none",
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@skill(
    "chrome.session",
    "Simpan/muat sesi Chrome (cookies + localStorage)",
    '{"action": "save", "path": "sessions/login.json"}',
)
def chrome_session(ctx) -> str:
    action = str(ctx.args.get("action") or "save")
    path = str(ctx.args.get("path") or "sessions/default.json")
    
    browser = make_chrome_advanced(ctx.device, ctx.cfg)
    try:
        with browser:
            # Ensure directory exists
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            
            if action == "save":
                browser.save_session(path)
                return json.dumps({"action": "save", "path": path, "success": True})
            elif action == "load":
                ok = browser.load_session(path)
                return json.dumps({"action": "load", "path": path, "success": ok})
            elif action == "cookies":
                cookies = browser.get_cookies()
                return json.dumps({"cookies": cookies, "count": len(cookies)})
            else:
                return json.dumps({"error": f"action tidak dikenal: {action}"})
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@skill(
    "chrome.pdf",
    "Simpan halaman sebagai PDF",
    '{"url": "https://example.com", "path": "shots/page.pdf", "landscape": false}',
)
def chrome_pdf(ctx) -> str:
    url = str(ctx.args.get("url") or "").strip()
    if not url:
        raise ValueError("argumen wajib: --arg url=<URL>")
    path = str(ctx.args.get("path") or f"shots/chrome_{int(time.time())}.pdf")
    landscape = ctx.args.get("landscape", False)
    
    browser = make_chrome_advanced(ctx.device, ctx.cfg)
    try:
        with browser:
            browser.navigate(url)
            pdf_path = browser.pdf(path, landscape=landscape)
        return json.dumps({
            "url": url,
            "pdf": str(pdf_path),
            "landscape": landscape,
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e), "url": url}, ensure_ascii=False)


# ──────────────────────────────────────────────────────────────────────
# Auto-import when module loaded
# ──────────────────────────────────────────────────────────────────────

# Skills are registered via @skill decorator
# Import this module in agent.py to activate