"""Skill: jalankan flow automation dari file YAML/JSON."""
from __future__ import annotations

import json
from pathlib import Path

from modules.flow import execute_flow, load_flow
from modules.skills.base import skill


@skill(
    "flow.run",
    "Jalankan flow YAML/JSON (DSL: tap, type, wait, assert, screenshot)",
    '{"file": "flows/calculator_7x8.yaml"}',
)
def flow_run(ctx) -> str:
    file_arg = str(ctx.args.get("file") or "").strip()
    if not file_arg:
        raise ValueError("argumen wajib: --arg file=flows/<nama>.yaml")

    path = Path(file_arg)
    if not path.is_absolute():
        flows_dir = Path(ctx.cfg.get("paths", {}).get("flows", "flows"))
        path = (Path.cwd() / flows_dir / file_arg).resolve()

    flow = load_flow(path)
    result = execute_flow(ctx, flow)
    return json.dumps(result, ensure_ascii=False, indent=2)
