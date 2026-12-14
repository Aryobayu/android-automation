"""Skill: workflow YAML (retry, checkpoint, resume)."""
from __future__ import annotations

import json

from modules.errors import WorkflowAborted
from modules.memory import Memory
from modules.skills.base import skill
from modules.workflow import WorkflowEngine, load_workflow


@skill(
    "workflow.run",
    "Jalankan workflow YAML (action/skill, retry, checkpoint, resume)",
    '{"name": "client_qa", "package": "app.mihon", "resume": false}',
)
def workflow_run(ctx) -> str:
    name = str(ctx.args.get("name") or ctx.args.get("workflow") or "").strip()
    if not name:
        raise ValueError("argumen wajib: --arg name=<workflow>")

    spec = load_workflow(ctx.cfg, name)
    dry_run = bool(ctx.args.get("dry_run", False))
    memory = Memory.from_config(ctx.cfg)
    engine = WorkflowEngine(ctx, memory=memory)
    try:
        try:
            result = engine.run(
                spec,
                dry_run=dry_run,
                resume=bool(ctx.args.get("resume", False)),
            )
        except WorkflowAborted as exc:
            result = {
                "workflow": spec.get("name", name),
                "status": "ABORTED",
                "error": str(exc),
                "failed_steps": engine.failed_steps,
            }
            ctx.step("Workflow", "FAIL", str(exc))
    finally:
        memory.close()

    if dry_run:
        ctx.step(
            "Workflow plan",
            "INFO",
            f"{len(result.get('steps', []))} langkah direncanakan (tanpa eksekusi)",
        )

    return json.dumps(result, ensure_ascii=False, indent=2)
