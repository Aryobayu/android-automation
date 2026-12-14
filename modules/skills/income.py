"""Skill: pencarian lead QA untuk monetisasi (tanpa device)."""
from __future__ import annotations

import json

from modules.income import scan_leads
from modules.memory import Memory
from modules.skills.base import skill


@skill(
    "income.scan",
    "Cari lowongan/lead QA dari sumber publik, skor, simpan ke SQLite",
    '{"dry_run": false}',
    requires_device=False,
)
def income_scan(ctx) -> str:
    dry_run = bool(ctx.args.get("dry_run", False))
    sources = ctx.args.get("sources")
    if isinstance(sources, str):
        sources = [x.strip() for x in sources.split(",") if x.strip()]

    memory = Memory.from_config(ctx.cfg)
    try:
        result = scan_leads(ctx.cfg, memory, sources=sources, dry_run=dry_run)
    finally:
        memory.close()

    ctx.step(
        "Lead scan",
        "INFO",
        f"{result['scanned']} lowongan dipindai · {result['new']} lead baru "
        f"· {result['duplicates']} duplikat · {len(result['errors'])} sumber gagal",
    )
    for error in result["errors"]:
        ctx.step(
            f"Sumber {error['source']}",
            "SKIP",
            error["error"],
        )
    top = result["leads"][:5]
    detail = "; ".join(
        f"{lead['title'][:60]} ({lead['score']})" for lead in top
    ) or "tidak ada lead baru"
    ctx.step("Lead teratas", "INFO", detail)

    return json.dumps(result, ensure_ascii=False, indent=2)
