"""Skill: riset peluang freelance (Freelancer API + Upwork via Chrome)."""
from __future__ import annotations

import json
from pathlib import Path

from modules.browser import ChromeBrowser
from modules.income import export_markdown
from modules.memory import Memory
from modules.opportunities import scan_opportunities
from modules.skills.base import skill


@skill(
    "opps.scan",
    "Scan peluang QA di Freelancer + Upwork lewat Chrome HP",
    '{"queries": ["android qa"], "dry_run": false}',
)
def opps_scan(ctx) -> str:
    sources = ctx.args.get("sources")
    if isinstance(sources, str):
        sources = [sources]
    queries = ctx.args.get("queries")
    if isinstance(queries, str):
        queries = [queries]
    dry_run = bool(ctx.args.get("dry_run", False))

    browser = None
    try:
        if not sources or "upwork" in sources:
            browser = ChromeBrowser(ctx.device, ctx.cfg)
        memory = Memory.from_config(ctx.cfg)
        try:
            result = scan_opportunities(
                ctx.cfg,
                memory,
                browser=browser,
                device=ctx.device,
                sources=sources,
                queries=queries,
                dry_run=dry_run,
            )
        finally:
            memory.close()
    finally:
        if browser is not None:
            browser.close()

    if result.get("errors"):
        for error in result["errors"]:
            ctx.step(
                f"Sumber {error['source']}",
                "WARN",
                error["error"][:240],
            )
    ctx.step(
        "Scan peluang",
        "PASS" if result["scanned"] > 0 else "FAIL",
        f"{result['scanned']} lowongan · {result['new']} lead baru · "
        f"{result['duplicates']} duplikat",
    )

    artifact = Path(ctx.run_dir) / "artifacts"
    artifact.mkdir(parents=True, exist_ok=True)
    (artifact / "opportunities.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    portfolio = str(
        ((ctx.cfg.get("income") or {}).get("leads") or {}).get("portfolio_url", "")
    )
    markdown = export_markdown(
        result["leads"], limit=20, portfolio_url=portfolio
    )
    (artifact / "opportunities.md").write_text(markdown, encoding="utf-8")
    ctx.report.add_step(
        "Ekspor hasil",
        "INFO",
        str(artifact / "opportunities.md"),
        [str(artifact / "opportunities.md")],
    )
    return json.dumps(result, ensure_ascii=False, indent=2)
