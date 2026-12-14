"""Riset peluang freelance: Freelancer API publik + Upwork lewat Chrome HP.

Kenapa Upwork lewat Chrome? Cloudflare memblokir `requests` dari PC (403),
tetapi Chrome asli di HP bisa membuka halaman pencarian dan menampilkan
lowongan. Kita hanya membaca halaman publik; tidak login, tidak melamar,
tidak mengirim pesan. Aksi tersebut tetap milik manusia.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus

import requests

from modules.browser import ChromeBrowser
from modules.errors import BrowserError
from modules.income import _clean, _present, score_lead
from modules.logging import get_logger
from modules.memory import Memory

USER_AGENT = "deeps-agent/0.4 (+real-device QA service)"
FREELANCER_API = "https://www.freelancer.com/api/projects/0.1/projects/active/"
UPWORK_SEARCH = "https://www.upwork.com/nx/search/jobs/?q={query}&sort=recency"
SOURCE_BONUS = {"upwork": 4, "freelancer": 2}

# Untuk bidding/peluang, judul harus benar-benar tentang testing. Lowongan
# "Modify Android Mobile Application" bukan calon pembeli jasa QA dan tidak
# boleh masuk daftar outreach.
TEST_SIGNALS = (
    "qa",
    "test",
    "tester",
    "testing",
    "bug",
    "smoke",
    "regression",
    "quality assurance",
    "usability",
    "appium",
    "manual testing",
    "closed testing",
)


def score_opportunity(
    title: str,
    tags: list[str] | None = None,
    description: str = "",
    keywords: list[str] | None = None,
) -> tuple[int, list[str]]:
    title_l = _clean(title).lower()
    if not any(_present(signal, title_l) for signal in TEST_SIGNALS):
        return 0, []
    return score_lead(title, tags, description, keywords)


# ------------------------------------------------------------------ freelancer
def format_budget(project: dict) -> str:
    budget = project.get("budget") or {}
    sign = str((project.get("currency") or {}).get("sign") or "$")
    minimum = budget.get("minimum")
    maximum = budget.get("maximum")
    if minimum and maximum:
        return f"{sign}{float(minimum):.0f} - {sign}{float(maximum):.0f}"
    if minimum:
        return f"from {sign}{float(minimum):.0f}"
    if maximum:
        return f"up to {sign}{float(maximum):.0f}"
    return ""


def normalize_freelancer(project: dict) -> dict:
    seo_url = str(project.get("seo_url") or "").strip()
    url = (
        f"https://www.freelancer.com/projects/{seo_url}"
        if seo_url
        else f"https://www.freelancer.com/projects/{project.get('id', '')}"
    )
    description = _clean(
        project.get("description") or project.get("preview_description") or ""
    )
    submitted = project.get("submitdate") or project.get("time_submitted")
    posted = ""
    if isinstance(submitted, (int, float)):
        posted = datetime.fromtimestamp(submitted, timezone.utc).strftime("%Y-%m-%d")
    return {
        "source": "freelancer",
        "title": _clean(project.get("title")),
        "url": url,
        "company": "",
        "tags": ["freelancer", str(project.get("type") or "")],
        "description": description,
        "budget": format_budget(project),
        "posted": posted,
    }


def fetch_freelancer(queries: list[str], limit: int = 20) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    for query in queries:
        response = requests.get(
            FREELANCER_API,
            params={
                "query": query,
                "limit": max(1, min(int(limit), 100)),
                "sort": "time_updated",
                "full_description": "true",
            },
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=25,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("status") != "success":
            raise BrowserError(f"Freelancer API menolak query '{query}'")
        for project in (payload.get("result") or {}).get("projects", []):
            normalized = normalize_freelancer(project)
            if not normalized["title"] or normalized["url"] in seen:
                continue
            seen.add(normalized["url"])
            items.append(normalized)
    return items


# ---------------------------------------------------------------------- upwork
def clean_job_url(url: str) -> str:
    return (url or "").split("?", 1)[0].strip()


JOB_ID_RE = re.compile(r"_~(\d+)")


def upwork_job_id(url: str) -> str:
    """Upwork memakai slug yang berbeda untuk lowongan yang sama; ID-nya stabil."""
    match = JOB_ID_RE.search(url or "")
    return match.group(1) if match else clean_job_url(url)


def parse_upwork_article(article: dict, query: str = "") -> dict | None:
    text = str(article.get("text") or "").strip()
    links = article.get("links") or []
    job_link = next(
        (link for link in links if "/jobs/" in str(link.get("href", ""))), None
    )
    if not job_link:
        return None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    title = _clean(job_link.get("text")) or (lines[1] if len(lines) > 1 else "")
    if not title:
        return None
    posted = next((line for line in lines if line.lower().startswith("posted")), "")
    budget = next(
        (
            line
            for line in lines
            if line.lower().startswith("hourly")
            or line.lower().startswith("fixed price")
            or line.lower().startswith("est. budget")
            or re.match(r"^\$[\d,.]+", line)
        ),
        "",
    )
    skip = re.compile(
        r"^(posted|hourly|fixed price|est\. budget|est\. time|intermediate|expert|"
        r"entry level|more than|less than|\$)",
        re.I,
    )
    description_lines = [
        line for line in lines if line != title and not skip.match(line)
    ]
    description = _clean(" ".join(description_lines), 600)
    return {
        "source": "upwork",
        "title": title,
        "url": clean_job_url(str(job_link.get("href"))),
        "company": "Upwork client",
        "tags": ["upwork", query] if query else ["upwork"],
        "description": description,
        "budget": _clean(budget),
        "posted": _clean(posted),
    }


def fetch_upwork(
    browser: ChromeBrowser, queries: list[str], limit: int = 12
) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    for query in queries:
        url = UPWORK_SEARCH.format(query=quote_plus(query))
        meta = browser.navigate(url)
        if meta.get("challenge"):
            raise BrowserError(
                f"Upwork menampilkan challenge '{meta['challenge']}' untuk '{query}'."
            )
        articles = browser.articles("article", limit=max(1, int(limit)))
        for article in articles:
            normalized = parse_upwork_article(article, query)
            if not normalized:
                continue
            key = upwork_job_id(normalized["url"])
            if key in seen:
                continue
            seen.add(key)
            items.append(normalized)
        time.sleep(1.5)
    return items


# ----------------------------------------------------------------------- scan
def scan_opportunities(
    cfg: dict,
    memory: Memory,
    browser: ChromeBrowser | None = None,
    device: Any = None,
    sources: list[str] | None = None,
    queries: list[str] | None = None,
    dry_run: bool = False,
) -> dict:
    logger = get_logger("opportunities")
    settings = cfg.get("opportunities") or {}
    source_names = sources or [
        str(s) for s in settings.get("sources", ["freelancer", "upwork"])
    ]
    query_list = queries or [
        str(q) for q in settings.get("queries", ["android qa"])
    ]
    keywords = [
        str(k) for k in ((cfg.get("income") or {}).get("leads") or {}).get("keywords", [])
    ]
    limits = {
        "freelancer": max(1, int(settings.get("freelancer_limit", 20))),
        "upwork": max(1, int(settings.get("upwork_limit", 12))),
    }

    raw: dict[str, list[dict]] = {}
    errors: list[dict] = []

    if "freelancer" in source_names:
        try:
            raw["freelancer"] = fetch_freelancer(
                query_list, limit=limits["freelancer"]
            )
        except Exception as exc:  # noqa: BLE001 - satu sumber gagal tidak stop
            logger.warning("freelancer gagal: %s", exc)
            errors.append({"source": "freelancer", "error": str(exc)[:300]})

    if "upwork" in source_names:
        try:
            if browser is None:
                if device is None:
                    raise BrowserError("Upwork butuh device + Chrome (CDP).")
                browser = ChromeBrowser(device, cfg)
            raw["upwork"] = fetch_upwork(
                browser, query_list, limit=limits["upwork"]
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("upwork gagal: %s", exc)
            errors.append({"source": "upwork", "error": str(exc)[:300]})

    scanned = 0
    new_leads: list[dict] = []
    duplicates = 0

    for source, items in raw.items():
        scanned += len(items)
        candidates: list[dict] = []
        for item in items:
            score, matched = score_opportunity(
                item.get("title", ""),
                item.get("tags") or [],
                item.get("description", ""),
                keywords,
            )
            if score <= 0:
                continue
            score += SOURCE_BONUS.get(source, 0)
            candidate = {
                **item,
                "score": score,
                "matched": matched,
                "snippet": _clean(
                    f"{item.get('budget', '')} · {item.get('description', '')}", 300
                ),
            }
            candidates.append(candidate)

        candidates.sort(key=lambda lead: lead["score"], reverse=True)
        for lead in candidates[: limits.get(source, 20)]:
            if dry_run:
                new_leads.append(lead)
                continue
            added = memory.add_lead(
                source=lead["source"],
                title=lead["title"],
                url=lead["url"],
                tags=lead.get("tags") or [],
                company=lead.get("company") or "",
                score=lead["score"],
                snippet=lead.get("snippet") or "",
            )
            if added:
                new_leads.append(lead)
            else:
                duplicates += 1

    logger.info(
        "opportunity scan scanned=%s new=%s duplicate=%s errors=%s",
        scanned,
        len(new_leads),
        duplicates,
        len(errors),
    )
    return {
        "sources": source_names,
        "queries": query_list,
        "scanned": scanned,
        "new": len(new_leads),
        "duplicates": duplicates,
        "errors": errors,
        "leads": new_leads,
    }
