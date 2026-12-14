"""
Scheduler - Evaluates metrics and decides tuning actions.
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional
from dataclasses import dataclass

from shared.protocol import MetricsPayload, TuneRequestPayload
from orchestrator.planner import Task, TaskPriority


@dataclass
class SchedulerConfig:
    thermal_check_interval: int = 5
    battery_check_interval: int = 30
    fps_check_interval: int = 2
    cooldown_period: int = 60  # seconds between same strategy


class Scheduler:
    """Evaluates system metrics and schedules tuning actions."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.scheduler_config = SchedulerConfig()
        self._last_actions: Dict[str, float] = {}  # strategy -> timestamp
        self._pending_tasks: List[Task] = []

    def evaluate(self, metrics: MetricsPayload) -> List[TuneRequestPayload]:
        """Evaluate metrics and return tune requests."""
        actions = []

        # Thermal evaluation (highest priority)
        thermal_action = self._evaluate_thermal(metrics)
        if thermal_action:
            actions.append(thermal_action)

        # Battery evaluation
        battery_action = self._evaluate_battery(metrics)
        if battery_action:
            actions.append(battery_action)

        # FPS evaluation
        fps_action = self._evaluate_fps(metrics)
        if fps_action:
            actions.append(fps_action)

        # Memory evaluation
        memory_action = self._evaluate_memory(metrics)
        if memory_action:
            actions.append(memory_action)

        return actions

    def _evaluate_thermal(self, metrics: MetricsPayload) -> Optional[TuneRequestPayload]:
        thresholds = self.config.get("thresholds", {}).get("thermal", {})
        max_temp = max(metrics.thermal.zones.values()) if metrics.thermal.zones else 0

        if max_temp >= thresholds.get("critical_c", 55):
            return self._maybe_emit("thermal_throttle_critical", TuneRequestPayload(
                strategy="thermal_throttle",
                priority=10,
                parameters={"thermal_limit": 2, "refresh_rate": 30, "fps_limit": 30}
            ))
        elif max_temp >= thresholds.get("throttle_c", 48):
            return self._maybe_emit("thermal_throttle", TuneRequestPayload(
                strategy="thermal_throttle",
                priority=8,
                parameters={"thermal_limit": 1, "refresh_rate": 60, "fps_limit": 30}
            ))
        elif max_temp >= thresholds.get("warning_c", 42):
            return self._maybe_emit("thermal_warning", TuneRequestPayload(
                strategy="thermal_throttle",
                priority=5,
                parameters={"thermal_limit": 1, "refresh_rate": 60}
            ))
        elif max_temp <= thresholds.get("recovery_c", 38):
            # Recovery - can restore performance
            if self._last_actions.get("thermal_throttle", 0) > 0:
                return self._maybe_emit("thermal_recovery", TuneRequestPayload(
                    strategy="quality_boost",
                    priority=2,
                    parameters={"refresh_rate": 90, "game_mode": "performance"}
                ))

        return None

    def _evaluate_battery(self, metrics: MetricsPayload) -> Optional[TuneRequestPayload]:
        thresholds = self.config.get("thresholds", {}).get("battery", {})

        if metrics.battery.level <= thresholds.get("critical_percent", 10):
            return self._maybe_emit("battery_critical", TuneRequestPayload(
                strategy="battery_saver",
                priority=10,
                parameters={"refresh_rate": 30, "fps_limit": 30, "game_mode": "battery"}
            ))
        elif metrics.battery.level <= thresholds.get("low_percent", 20):
            return self._maybe_emit("battery_low", TuneRequestPayload(
                strategy="battery_saver",
                priority=6,
                parameters={"refresh_rate": 60, "fps_limit": 30, "game_mode": "battery"}
            ))
        elif metrics.battery.status == "charging" and metrics.battery.temperature_c < thresholds.get("temp_max_c", 40):
            # Charging and cool - can boost
            return self._maybe_emit("battery_boost", TuneRequestPayload(
                strategy="quality_boost",
                priority=1,
                parameters={"refresh_rate": 90, "game_mode": "performance"}
            ))

        return None

    def _evaluate_fps(self, metrics: MetricsPayload) -> Optional[TuneRequestPayload]:
        thresholds = self.config.get("thresholds", {}).get("fps", {})

        if metrics.fps.current_fps < thresholds.get("min_acceptable", 30):
            return self._maybe_emit("fps_critical", TuneRequestPayload(
                strategy="thermal_throttle",
                priority=9,
                parameters={"fps_limit": 30, "refresh_rate": 60}
            ))
        elif metrics.fps.current_fps < thresholds.get("target", 60):
            if metrics.fps.jank_count > 10:
                return self._maybe_emit("fps_jank", TuneRequestPayload(
                    strategy="game_mode",
                    priority=4,
                    parameters={"game_mode": "performance", "target_package": "foreground"}
                ))

        return None

    def _evaluate_memory(self, metrics: MetricsPayload) -> Optional[TuneRequestPayload]:
        thresholds = self.config.get("thresholds", {}).get("memory", {})

        if metrics.memory.available_mb < thresholds.get("available_min_mb", 512):
            return self._maybe_emit("memory_low", TuneRequestPayload(
                strategy="battery_saver",
                priority=5,
                parameters={"game_mode": "battery"}
            ))

        return None

    def _maybe_emit(self, action_key: str, action: TuneRequestPayload) -> Optional[TuneRequestPayload]:
        """Check cooldown and emit action."""
        import time
        now = time.time()
        last = self._last_actions.get(action_key, 0)

        if now - last >= self.scheduler_config.cooldown_period:
            self._last_actions[action_key] = now
            return action

        return None

    def add_task(self, task: Task):
        """Add task to queue."""
        self._pending_tasks.append(task)
        self._pending_tasks.sort(key=lambda t: t.priority.value, reverse=True)

    def get_next_task(self) -> Optional[Task]:
        """Get next executable task."""
        for i, task in enumerate(self._pending_tasks):
            if all(dep in self._completed_tasks for dep in (task.dependencies or [])):
                return self._pending_tasks.pop(i)
        return None

    @property
    def _completed_tasks(self) -> set:
        # In production, track completed task IDs
        return set()