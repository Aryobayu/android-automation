"""Workflow engine: langkah action/skill, retry, checkpoint, resume.

Workflow = urutan langkah yang bisa dicampur:
  - action: aksi DSL (sama dengan modules.flow)
  - skill:  skill terdaftar (modules.skills.base)

Contoh:
    name: client_qa
    max_seconds: 300
    vars:
      package: app.mihon
    steps:
      - id: health
        skill: system.health
      - id: open
        action: open_app
        package: "{{ package }}"
        retry: 2
"""
from __future__ import annotations

import json
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from modules.errors import (
    AssertionFailed,
    SafetyViolation,
    WorkflowAborted,
    WorkflowError,
    is_retryable,
)
from modules.flow import render, run_action
from modules.logging import get_logger
from modules.memory import Memory
from modules.skills.base import get_skill


class WorkflowTimeout(WorkflowAborted):
    """Workflow melewati batas waktu."""


# ---------------------------------------------------------------------- loading
def workflows_dir(cfg: dict) -> Path:
    root = Path(cfg.get("_root") or Path.cwd())
    return root / cfg.get("paths", {}).get("workflows", "workflows")


def resolve_workflow_path(cfg: dict, name_or_path: str) -> Path:
    candidate = Path(name_or_path)
    if candidate.exists():
        return candidate
    if candidate.suffix.lower() not in {".yaml", ".yml", ".json"}:
        candidate = candidate.with_suffix(".yaml")
    path = workflows_dir(cfg) / candidate
    if not path.exists():
        available = ", ".join(sorted(p.stem for p in workflows_dir(cfg).glob("*.y*ml")))
        raise WorkflowError(
            f"Workflow '{name_or_path}' tidak ditemukan di {workflows_dir(cfg)}. "
            f"Tersedia: {available or '(kosong)'}"
        )
    return path


def load_workflow(cfg: dict, name_or_path: str) -> dict:
    path = resolve_workflow_path(cfg, name_or_path)
    try:
        if path.suffix.lower() in {".yaml", ".yml"}:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        else:
            data = json.loads(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, json.JSONDecodeError) as exc:
        raise WorkflowError(f"Workflow {path} tidak valid: {exc}") from exc

    if not isinstance(data, dict):
        raise WorkflowError("Workflow harus berupa object.")
    data.setdefault("name", path.stem)
    data["_path"] = str(path)
    validate_workflow(data)
    return data


def validate_workflow(spec: dict) -> None:
    steps = spec.get("steps")
    if not isinstance(steps, list) or not steps:
        raise WorkflowError("Workflow harus punya 'steps' berupa list tidak kosong.")

    seen: set[str] = set()
    for index, step in enumerate(steps, 1):
        if not isinstance(step, dict):
            raise WorkflowError(f"Step {index} bukan object.")
        has_action = bool(step.get("action"))
        has_skill = bool(step.get("skill"))
        if has_action == has_skill:
            raise WorkflowError(
                f"Step {index} harus punya tepat satu dari 'action' atau 'skill'."
            )
        step_id = str(step.get("id") or index)
        if step_id in seen:
            raise WorkflowError(f"Step id duplikat: {step_id!r}.")
        seen.add(step_id)
        failure = str(step.get("on_failure", spec.get("on_failure", "abort"))).lower()
        if failure not in {"abort", "continue"}:
            raise WorkflowError(
                f"Step {step_id}: on_failure harus 'abort' atau 'continue'."
            )
        retry = step.get("retry", 1)
        if not isinstance(retry, (int, dict)):
            raise WorkflowError(f"Step {step_id}: retry harus angka atau object.")


def plan_workflow(spec: dict, args: dict | None = None) -> dict:
    """Rencana eksekusi tanpa menyentuh device."""
    args = args or {}
    variables = _variables(spec, args)
    steps = []
    for index, step in enumerate(spec["steps"], 1):
        step_id = str(step.get("id") or index)
        kind = "skill" if step.get("skill") else "action"
        detail = step["skill"] if kind == "skill" else step["action"]
        name = render(step.get("name") or f"{step_id}: {detail}", variables)
        steps.append(
            {
                "index": index,
                "id": step_id,
                "name": name,
                "kind": kind,
                "detail": detail,
                "args": _render_deep(step.get("args", {}), variables),
                "retry": _retry_policy(step),
                "on_failure": str(
                    step.get("on_failure", spec.get("on_failure", "abort"))
                ).lower(),
            }
        )
    return {
        "workflow": spec.get("name", "unnamed"),
        "description": spec.get("description", ""),
        "checkpoint": spec.get("checkpoint", True),
        "max_seconds": spec.get("max_seconds", 600),
        "variables": variables,
        "steps": steps,
    }


# --------------------------------------------------------------------- helpers
def _variables(spec: dict, args: dict) -> dict:
    rendered = {
        key: _render_deep(value, args) for key, value in (spec.get("vars") or {}).items()
    }
    return {**rendered, **args}


def _render_deep(value: Any, variables: dict) -> Any:
    if isinstance(value, str):
        return render(value, variables)
    if isinstance(value, list):
        return [_render_deep(item, variables) for item in value]
    if isinstance(value, dict):
        return {key: _render_deep(item, variables) for key, item in value.items()}
    return value


def _retry_policy(step: dict) -> dict:
    raw = step.get("retry", 1)
    if isinstance(raw, int):
        return {"attempts": max(1, raw), "delay": 1.0, "backoff": 2.0}
    return {
        "attempts": max(1, int(raw.get("attempts", 1))),
        "delay": max(0.0, float(raw.get("delay", 1.0))),
        "backoff": max(1.0, float(raw.get("backoff", 2.0))),
    }


class WorkflowEngine:
    def __init__(self, ctx, memory: Memory | None = None):
        self.ctx = ctx
        self.cfg = ctx.cfg
        self.memory = memory or Memory.from_config(self.cfg)
        self.logger = get_logger("workflow")
        self.failed_steps: list[str] = []

    # ---------------------------------------------------------------- public
    def run(
        self,
        spec: dict,
        *,
        dry_run: bool = False,
        resume: bool = False,
    ) -> dict:
        if dry_run:
            return {**plan_workflow(spec, self.ctx.args), "status": "PLAN"}

        variables = _variables(spec, self.ctx.args)
        if variables != self.ctx.args:
            self.ctx = replace(self.ctx, args=variables)

        workflow_name = str(spec.get("name", "unnamed"))
        state_key = f"workflow:{workflow_name}:active"
        max_seconds = float(
            spec.get("max_seconds", self.cfg.get("agent", {}).get("max_seconds", 600))
        )
        started = time.time()
        completed: set[str] = set()
        instance = ""

        if spec.get("checkpoint", True):
            state = self.memory.get_state(state_key) or {}
            if resume and state.get("status") == "RUNNING" and state.get("instance"):
                instance = str(state["instance"])
                completed = {str(x) for x in state.get("completed", [])}
                started = float(state.get("started_epoch", started))
                self.ctx.step(
                    "Resume workflow",
                    "INFO",
                    f"melanjutkan {workflow_name} instance {instance} "
                    f"({len(completed)} langkah sudah selesai)",
                )
                self.logger.info(
                    "resume workflow=%s instance=%s completed=%s",
                    workflow_name,
                    instance,
                    sorted(completed),
                )
            else:
                instance = datetime.now().strftime("%Y%m%d_%H%M%S")
                self._save_state(state_key, instance, completed, started, "RUNNING")
                self.memory.start_run(
                    run_id=f"wf_{workflow_name}_{instance}",
                    goal=str(spec.get("description", "")),
                    workflow=workflow_name,
                    device_serial=str(self.cfg.get("device", {}).get("serial", "")),
                    meta={"args": variables, "path": spec.get("_path", "")},
                )
        else:
            instance = datetime.now().strftime("%Y%m%d_%H%M%S")

        status = "PASS"
        error_message = ""
        aborted = False
        step_index = 0
        try:
            for index, step in enumerate(spec["steps"], 1):
                step_index = index
                step_id = str(step.get("id") or index)
                name = render(step.get("name") or f"{step_id}", variables)

                if step_id in completed:
                    self.ctx.step(name, "SKIP", "sudah selesai (checkpoint)")
                    continue
                if time.time() - started > max_seconds:
                    raise WorkflowTimeout(
                        f"Workflow melewati batas {max_seconds:.0f}s "
                        f"sebelum langkah {step_id!r}."
                    )

                try:
                    detail, evidence = self._run_with_retry(step, step_id)
                except Exception as exc:  # noqa: BLE001 - diklasifikasikan di bawah
                    status = "FAIL"
                    failure_mode = str(
                        step.get("on_failure", spec.get("on_failure", "abort"))
                    ).lower()
                    failure_evidence = self._failure_shot(step_id)
                    self.ctx.step(name, "FAIL", str(exc), failure_evidence)
                    self.failed_steps.append(step_id)
                    self.logger.warning("step %s gagal: %s", step_id, exc)
                    if isinstance(exc, SafetyViolation):
                        raise
                    if failure_mode == "continue":
                        continue
                    aborted = True
                    error_message = str(exc)
                    wrapped = WorkflowAborted(
                        f"Workflow berhenti di langkah {step_id!r}: {exc}"
                    )
                    # Simpan klasifikasi error asli supaya checkpoint tahu ini
                    # kegagalan sementara (bisa di-resume) atau fatal.
                    wrapped.retryable = is_retryable(exc)  # type: ignore[attr-defined]
                    raise wrapped from exc

                self.ctx.step(name, "PASS", detail, evidence)
                completed.add(step_id)
                if spec.get("checkpoint", True):
                    self._save_state(
                        state_key, instance, completed, started, "RUNNING"
                    )
                if spec.get("checkpoint", True):
                    self.memory.record_step(
                        run_id=f"wf_{workflow_name}_{instance}",
                        idx=index,
                        name=name,
                        action=str(step.get("skill") or step.get("action") or ""),
                        status="PASS",
                        detail=detail,
                        evidence=evidence,
                    )
        except Exception as exc:  # noqa: BLE001 - semua kegagalan harus tercatat
            error_message = error_message or str(exc)
            aborted = True
            if not isinstance(exc, WorkflowAborted):
                self.logger.error("workflow %s error: %s", workflow_name, exc)
            if spec.get("checkpoint", True):
                state_status = (
                    "RUNNING"
                    if getattr(exc, "retryable", is_retryable(exc))
                    else "ABORTED"
                )
                self._save_state(
                    state_key, instance, completed, started, state_status
                )
            if isinstance(exc, WorkflowTimeout):
                raise
            if isinstance(exc, WorkflowAborted):
                raise
            raise WorkflowAborted(str(exc)) from exc
        finally:
            elapsed = round(time.time() - started, 1)
            final_status = status if not aborted else "ABORTED"
            if spec.get("checkpoint", True):
                if final_status == "PASS":
                    self._save_state(
                        state_key, instance, completed, started, "DONE"
                    )
                self.memory.finish_run(
                    run_id=f"wf_{workflow_name}_{instance}",
                    status=final_status,
                    meta={"elapsed_seconds": elapsed, "failed_steps": self.failed_steps},
                )

        return {
            "workflow": workflow_name,
            "instance": instance,
            "status": status,
            "steps_total": len(spec["steps"]),
            "steps_completed": len(completed),
            "failed_steps": self.failed_steps,
            "elapsed_seconds": round(time.time() - started, 1),
            "resumed": resume,
            "path": spec.get("_path", ""),
        }

    # --------------------------------------------------------------- internal
    def _run_with_retry(self, step: dict, step_id: str) -> tuple[str, list[str]]:
        policy = _retry_policy(step)
        attempts = policy["attempts"]
        last_error: Exception | None = None
        for attempt in range(1, attempts + 1):
            try:
                return self._execute_step(step)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                retryable = is_retryable(exc)
                if attempt >= attempts or not retryable:
                    raise
                delay = policy["delay"] * (policy["backoff"] ** (attempt - 1))
                self.ctx.step(
                    f"Retry {step_id} ({attempt}/{attempts - 1})",
                    "INFO",
                    f"{type(exc).__name__}: {exc} · coba lagi dalam {delay:.1f}s",
                )
                self.logger.info(
                    "retry step=%s attempt=%s/%s delay=%.1fs error=%s",
                    step_id,
                    attempt,
                    attempts - 1,
                    delay,
                    exc,
                )
                time.sleep(delay)
        raise last_error or WorkflowError(f"Step {step_id} gagal tanpa error.")

    def _execute_step(self, step: dict) -> tuple[str, list[str]]:
        if step.get("skill"):
            skill_name = str(step["skill"])
            spec = get_skill(skill_name)
            skill_args = _render_deep(step.get("args", {}), self.ctx.args)
            child_ctx = replace(self.ctx, args={**self.ctx.args, **skill_args})
            before = len(self.ctx.report.steps)
            output = spec.func(child_ctx) or ""
            new_steps = self.ctx.report.steps[before:]
            failed = [s for s in new_steps if s.status == "FAIL"]
            if failed:
                raise AssertionFailed(
                    f"skill {skill_name} melaporkan FAIL: "
                    f"{failed[0].name} — {failed[0].detail}"
                )
            detail = f"skill {skill_name} selesai"
            if output:
                detail += f": {output.strip().splitlines()[0][:200]}"
            return detail, []
        return run_action(self.ctx, str(step["action"]), step)

    def _failure_shot(self, step_id: str) -> list[str]:
        try:
            return [self.ctx.shot(f"fail_{step_id}")]
        except Exception:  # noqa: BLE001 - screenshot gagal tidak boleh menutupi error asli
            return []

    def _save_state(
        self,
        key: str,
        instance: str,
        completed: set[str],
        started: float,
        status: str,
    ) -> None:
        self.memory.set_state(
            key,
            {
                "instance": instance,
                "completed": sorted(completed),
                "started_epoch": started,
                "status": status,
                "updated_at": datetime.now().isoformat(timespec="seconds"),
            },
        )
