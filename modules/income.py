"""Income engine: cari lowongan/lead QA, skor, simpan ke SQLite, ekspor outreach.

Sumber publik (tanpa login):
  - RemoteOK API
  - Remotive API
  - We Work Remotely RSS

Modul ini tidak mengirim pesan otomatis. Ia menyiapkan daftar target + draft
pesan; user yang memutuskan dan mengirim. Itu batas yang aman dan legal.
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

import requests

from modules.logging import get_logger
from modules.memory import Memory

USER_AGENT = "deeps-agent/0.3 (+real-device QA service)"

# Bobot keyword. Kata kunci pendek dicek dengan word boundary supaya "qa"
# tidak cocok dengan "quality" dan "test" tidak cocok dengan "latest".
KEYWORD_WEIGHTS = {
    "qa": 8,
    "sdet": 8,
    "quality assurance": 7,
    "test automation": 6,
    "tester": 6,
    "testing": 5,
    "test": 4,
    "android": 6,
    "mobile": 5,
    "appium": 6,
    "espresso": 6,
    "detox": 6,
    "maestro": 5,
    "flutter": 3,
    "react native": 3,
    "automation": 3,
    "mobile app": 4,
}

ANCHORS = {
    "qa",
    "sdet",
    "quality assurance",
    "quality engineer",
    "test automation",
    "test engineer",
    "software engineer in test",
    "tester",
    "testing",
    "test",
    "android",
    "mobile",
    "mobile app",
    "mobile developer",
    "appium",
    "espresso",
    "detox",
    "maestro",
}

# Judul yang jelas bukan target jasa QA. Filter ini mencegah tag soup dari
# RemoteOK (mis. "mobile" di lowongan marketing) masuk ke daftar outreach.
NEGATIVE_TITLE_WORDS = {
    "sales",
    "marketing",
    "recruiter",
    "talent",
    "customer service",
    "support",
    "designer",
    "design",
    "clinical",
    "medical",
    "shipping",
    "inventory",
    "affiliate",
    "partnership",
    "content reviewer",
    "accountant",
    "finance",
}

SOURCE_BONUS = {"remoteok": 3, "remotive": 2, "weworkremotely": 1}

TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class Lead:
    source: str
    title: str
    url: str
    company: str = ""
    tags: list[str] = field(default_factory=list)
    score: int = 0
    snippet: str = ""
    found_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _clean(value: Any, limit: int = 0) -> str:
    text = html.unescape(str(value or ""))
    text = TAG_RE.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] if limit else text


def _present(keyword: str, haystack: str) -> bool:
    keyword = keyword.strip().lower()
    if not keyword:
        return False
    if " " in keyword:
        return keyword in haystack
    return re.search(rf"\b{re.escape(keyword)}\b", haystack) is not None


def score_lead(
    title: str,
    tags: list[str] | None = None,
    description: str = "",
    keywords: list[str] | None = None,
) -> tuple[int, list[str]]:
    """Return (score, matched keywords). 0 = tidak relevan."""
    tags = tags or []
    keywords = [k.lower().strip() for k in (keywords or KEYWORD_WEIGHTS) if k.strip()]
    title_l = _clean(title).lower()
    tags_l = " ".join(_clean(t) for t in tags).lower()
    desc_l = _clean(description, 4000).lower()

    # Judul harus mengandung sinyal kuat. Tag saja tidak cukup: API seperti
    # RemoteOK menempelkan tag "testing"/"mobile" ke lowongan yang tidak relevan.
    if not any(_present(anchor, title_l) for anchor in ANCHORS):
        return 0, []
    strong_title = any(
        _present(anchor, title_l)
        for anchor in ("qa", "sdet", "test", "tester", "testing", "android", "mobile", "appium")
    )
    if not strong_title and any(word in title_l for word in NEGATIVE_TITLE_WORDS):
        return 0, []

    score = 0
    matched: list[str] = []
    for keyword in keywords:
        weight = KEYWORD_WEIGHTS.get(keyword, 2)
        hit = False
        if _present(keyword, title_l):
            score += weight * 2
            hit = True
        elif _present(keyword, tags_l):
            score += weight
            hit = True
        elif _present(keyword, desc_l):
            score += max(1, weight // 2)
            hit = True
        if hit:
            matched.append(keyword)
    return score, matched


# ------------------------------------------------------------------- fetching
def _get(url: str, params: dict | None = None) -> requests.Response:
    response = requests.get(
        url,
        params=params,
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
        timeout=25,
    )
    response.raise_for_status()
    return response


def fetch_remoteok() -> list[dict]:
    items = _get("https://remoteok.com/api").json()
    leads = []
    for item in items:
        title = item.get("position") or item.get("title") or ""
        if not title:
            continue  # item legal pertama tidak punya position
        leads.append(
            {
                "source": "remoteok",
                "title": _clean(title),
                "url": item.get("url") or (
                    f"https://remoteok.com/remote-jobs/{item.get('slug', '')}"
                ),
                "company": _clean(item.get("company")),
                "tags": [str(t) for t in item.get("tags") or []],
                "description": item.get("description") or "",
            }
        )
    return leads


def fetch_remotive() -> list[dict]:
    payload = _get(
        "https://remotive.com/api/remote-jobs", params={"limit": 100}
    ).json()
    leads = []
    for item in payload.get("jobs", []):
        leads.append(
            {
                "source": "remotive",
                "title": _clean(item.get("title")),
                "url": item.get("url") or "",
                "company": _clean(item.get("company_name")),
                "tags": [
                    str(t) for t in (item.get("tags") or []) + [item.get("category", "")]
                    if t
                ],
                "description": item.get("description") or "",
            }
        )
    return leads


def fetch_weworkremotely() -> list[dict]:
    response = _get(
        "https://weworkremotely.com/categories/remote-programming-jobs.rss"
    )
    root = ET.fromstring(response.content)
    leads = []
    for item in root.findall("./channel/item"):
        leads.append(
            {
                "source": "weworkremotely",
                "title": _clean(item.findtext("title")),
                "url": (item.findtext("link") or "").strip(),
                "company": _clean(item.findtext("title")).split(":")[0],
                "tags": [item.findtext("category") or ""],
                "description": item.findtext("description") or "",
            }
        )
    return leads


SOURCES = {
    "remoteok": fetch_remoteok,
    "remotive": fetch_remotive,
    "weworkremotely": fetch_weworkremotely,
}


# ----------------------------------------------------------------------- scan
def scan_leads(
    cfg: dict,
    memory: Memory,
    sources: list[str] | None = None,
    dry_run: bool = False,
) -> dict:
    logger = get_logger("income")
    settings = (cfg.get("income") or {}).get("leads") or {}
    keywords = [str(k) for k in settings.get("keywords", [])]
    max_per_source = max(1, int(settings.get("max_per_source", 25)))
    source_names = sources or [str(s) for s in settings.get("sources", [])]

    new_leads: list[Lead] = []
    duplicates = 0
    errors: list[dict] = []
    scanned = 0

    for source_name in source_names:
        fetcher = SOURCES.get(source_name)
        if fetcher is None:
            errors.append({"source": source_name, "error": "sumber tidak dikenal"})
            continue
        try:
            raw_items = fetcher()
        except Exception as exc:  # noqa: BLE001 - satu sumber gagal tidak stop semua
            logger.warning("source %s gagal: %s", source_name, exc)
            errors.append({"source": source_name, "error": str(exc)[:300]})
            continue

        scanned += len(raw_items)
        candidates: list[Lead] = []
        for item in raw_items:
            title = item.get("title", "")
            tags = item.get("tags", [])
            score, _matched = score_lead(
                title, tags, item.get("description", ""), keywords
            )
            if score <= 0:
                continue
            score += SOURCE_BONUS.get(source_name, 0)
            candidates.append(
                Lead(
                    source=source_name,
                    title=title,
                    url=item.get("url", ""),
                    company=item.get("company", ""),
                    tags=[_clean(t) for t in tags if _clean(t)],
                    score=score,
                    snippet=_clean(item.get("description"), 260),
                )
            )

        candidates.sort(key=lambda lead: lead.score, reverse=True)
        for lead in candidates[:max_per_source]:
            if dry_run:
                new_leads.append(lead)
                continue
            added = memory.add_lead(
                source=lead.source,
                title=lead.title,
                url=lead.url,
                tags=lead.tags,
                company=lead.company,
                score=lead.score,
                snippet=lead.snippet,
            )
            if added:
                new_leads.append(lead)
            else:
                duplicates += 1

    logger.info(
        "lead scan scanned=%s new=%s duplicate=%s errors=%s",
        scanned,
        len(new_leads),
        duplicates,
        len(errors),
    )
    return {
        "sources": source_names,
        "scanned": scanned,
        "new": len(new_leads),
        "duplicates": duplicates,
        "errors": errors,
        "leads": [lead.as_dict() for lead in new_leads],
    }


# --------------------------------------------------------------------- export
def draft_message(lead: dict, portfolio_url: str = "") -> str:
    company = lead.get("company") or "there"
    title = lead.get("title") or "the QA role"
    link = portfolio_url or "<LINK>"
    return (
        f"Hi {company} — I saw you're hiring for {title}. I run real-device "
        "Android QA smoke tests (launch, UI render, scroll, crash/ANR scan) on "
        "a physical Android 13 device with screenshot + video evidence. If you "
        "need extra test capacity, I can run a 15-minute smoke pass and send "
        "the report the same day. Sample report: "
        f"{link} — worth a look?"
    )


def export_markdown(
    leads: list[dict], limit: int = 20, portfolio_url: str = ""
) -> str:
    lines = [
        "# Lead QA — Real-Device Testing",
        "",
        f"Diekspor: {datetime.now().strftime('%Y-%m-%d %H:%M')} · {len(leads[:limit])} lead",
        "",
    ]
    for index, lead in enumerate(leads[:limit], 1):
        tags = ", ".join(lead.get("tags") or [])[:120]
        lines.extend(
            [
                f"## {index}. {lead.get('title', '')}",
                f"- **Company:** {lead.get('company') or '-'}",
                f"- **Source:** {lead.get('source')} · score {lead.get('score', 0)}",
                f"- **Tags:** {tags or '-'}",
                f"- **URL:** {lead.get('url', '')}",
                f"- **Snippet:** {lead.get('snippet', '')}",
                "",
                "**Draft outreach:**",
                "",
                f"> {draft_message(lead, portfolio_url)}",
                "",
            ]
        )
    return "\n".join(lines)
