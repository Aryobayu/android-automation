"""Skill registry + context yang dipakai semua skill."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


@dataclass
class Skill:
    name: str
    description: str
    params: str
    func: Callable[["SkillContext"], str]
    requires_device: bool = True


SKILLS: dict[str, Skill] = {}


def skill(name: str, description: str, params: str = "{}", requires_device: bool = True):
    def decorator(func: Callable[["SkillContext"], str]):
        SKILLS[name] = Skill(
            name=name,
            description=description,
            params=params,
            func=func,
            requires_device=requires_device,
        )
        return func

    return decorator


def get_skill(name: str) -> Skill:
    if name not in SKILLS:
        available = ", ".join(sorted(SKILLS)) or "(kosong)"
        raise KeyError(f"Skill '{name}' tidak dikenal. Tersedia: {available}")
    return SKILLS[name]


@dataclass
class SkillContext:
    device: Any
    actions: Any
    perception: Any
    cfg: dict
    args: dict
    report: Any
    run_dir: Path

    def shot(self, name: str) -> str:
        path = self.run_dir / "screenshots" / f"{name}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.device.d.screenshot(str(path))
        return str(path.relative_to(self.run_dir))

    def step(
        self,
        name: str,
        status: str = "INFO",
        detail: str = "",
        evidence: list[str] | None = None,
        duration_ms: int = 0,
    ) -> None:
        self.report.add_step(name, status, detail, evidence, duration_ms)

    def check(
        self,
        name: str,
        ok: bool,
        pass_detail: str = "",
        fail_detail: str = "",
        evidence: list[str] | None = None,
    ) -> bool:
        self.step(
            name,
            "PASS" if ok else "FAIL",
            pass_detail if ok else fail_detail,
            evidence,
        )
        return ok
