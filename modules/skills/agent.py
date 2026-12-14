"""Skill: navigasi otonom berbasis goal (observe → decide → act → verify)."""
from __future__ import annotations

import json

from modules.memory import Memory
from modules.runtime import AutonomousRuntime
from modules.skills.base import skill


@skill(
    "agent.pursue",
    "Navigasi otonom: cari target di app, scroll, tutup dialog, verifikasi",
    '{"package": "com.android.settings", "target": "Tentang telepon"}',
)
def agent_pursue(ctx) -> str:
    package = str(ctx.args.get("package") or ctx.args.get("app") or "").strip()
    target = str(ctx.args.get("target") or "").strip()
    if not package:
        raise ValueError("argumen wajib: --arg package=<package>")
    if not target:
        raise ValueError("argumen wajib: --arg target=<teks yang dicari>")

    success = ctx.args.get("success")
    goal = {
        "name": str(ctx.args.get("name") or f"Cari {target}"),
        "app": {
            "package": package,
            "activity": ctx.args.get("activity") or None,
        },
        "target": target,
        "success": success if success else None,
        "max_steps": int(ctx.args.get("max_steps", 12)),
        "max_scrolls": int(ctx.args.get("max_scrolls", 5)),
        "max_backtracks": int(ctx.args.get("max_backtracks", 0)),
        "scroll": bool(ctx.args.get("scroll", True)),
        "screenshot": bool(ctx.args.get("screenshot", True)),
        "settle": float(ctx.args.get("settle", 1.0)),
    }
    if ctx.args.get("dismiss_labels"):
        raw = str(ctx.args["dismiss_labels"])
        goal["dismiss_labels"] = [x.strip() for x in raw.split(",") if x.strip()]

    memory = Memory.from_config(ctx.cfg)
    try:
        result = AutonomousRuntime(ctx, memory).pursue(goal)
    finally:
        memory.close()

    return json.dumps(result, ensure_ascii=False, indent=2)
