"""
Planner - Goal decomposition and task planning.
"""
from __future__ import annotations

from typing import Dict, Any, List
from dataclasses import dataclass
from enum import Enum


class TaskType(str, Enum):
    RESEARCH = "research"
    TUNE = "tune"
    MONITOR = "monitor"
    AUTOMATE = "automate"
    BENCHMARK = "benchmark"


class TaskPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class Task:
    id: str
    type: TaskType
    priority: TaskPriority
    params: Dict[str, Any]
    dependencies: List[str] = None
    estimated_duration: float = 0  # seconds


class Planner:
    """Decomposes high-level goals into executable task graphs."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config

    def plan_research(self, query: str, depth: int = 2) -> List[Task]:
        """Plan a research task."""
        return [
            Task(
                id="research_1",
                type=TaskType.RESEARCH,
                priority=TaskPriority.NORMAL,
                params={"query": query, "depth": depth},
            )
        ]

    def plan_tune(self, strategy: str, target_package: str = None, **params) -> List[Task]:
        """Plan a tuning task."""
        return [
            Task(
                id="tune_1",
                type=TaskType.TUNE,
                priority=TaskPriority.HIGH,
                params={"strategy": strategy, "target_package": target_package, **params},
            )
        ]

    def plan_monitoring(self, duration: int = 3600, interval: int = 1) -> List[Task]:
        """Plan continuous monitoring."""
        return [
            Task(
                id="monitor_1",
                type=TaskType.MONITOR,
                priority=TaskPriority.LOW,
                params={"duration": duration, "interval": interval},
                estimated_duration=duration,
            )
        ]

    def plan_benchmark(self, package: str, duration: int = 60) -> List[Task]:
        """Plan a benchmark run."""
        return [
            Task(
                id="bench_prepare",
                type=TaskType.TUNE,
                priority=TaskPriority.HIGH,
                params={"strategy": "game_mode", "target_package": package, "game_mode": "performance"},
            ),
            Task(
                id="bench_run",
                type=TaskType.BENCHMARK,
                priority=TaskPriority.NORMAL,
                params={"package": package, "duration": duration},
                dependencies=["bench_prepare"],
                estimated_duration=duration + 10,
            ),
            Task(
                id="bench_cooldown",
                type=TaskType.TUNE,
                priority=TaskPriority.NORMAL,
                params={"strategy": "thermal_throttle", "target_package": package},
                dependencies=["bench_run"],
            ),
        ]

    def create_task_graph(self, goal: str, context: Dict[str, Any]) -> List[Task]:
        """Create task graph from natural language goal."""
        goal_lower = goal.lower()

        if "research" in goal_lower or "find" in goal_lower or "search" in goal_lower:
            query = goal.replace("research", "").replace("find", "").replace("search", "").strip()
            return self.plan_research(query)

        elif "tune" in goal_lower or "optimize" in goal_lower or "boost" in goal_lower:
            if "game" in goal_lower or "performance" in goal_lower:
                return self.plan_tune("game_mode", game_mode="performance")
            elif "battery" in goal_lower or "save" in goal_lower:
                return self.plan_tune("battery_saver")
            elif "thermal" in goal_lower or "cool" in goal_lower:
                return self.plan_tune("thermal_throttle")
            else:
                return self.plan_tune("quality_boost")

        elif "benchmark" in goal_lower or "test" in goal_lower:
            # Extract package name if mentioned
            import re
            pkg_match = re.search(r'([a-z]+\.[a-z]+\.[a-z]+)', goal)
            package = pkg_match.group(1) if pkg_match else "com.android.chrome"
            return self.plan_benchmark(package)

        elif "monitor" in goal_lower or "watch" in goal_lower:
            return self.plan_monitoring()

        # Default: research
        return self.plan_research(goal)