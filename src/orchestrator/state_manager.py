"""
State Manager - Persistent state, metrics history, pending operations.
"""
from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Dict, Any, List, Optional
from collections import defaultdict
from dataclasses import dataclass, field

from shared.protocol import MetricsPayload


@dataclass
class PendingOperation:
    correlation_id: str
    future: asyncio.Future
    created_at: float
    timeout: float


class StateManager:
    """Manages orchestrator state."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.state_dir = Path(config.get("state_dir", "/tmp/ai-agent-orchestrator"))
        self.state_dir.mkdir(parents=True, exist_ok=True)

        # In-memory state
        self.metrics_history: Dict[str, List[MetricsPayload]] = defaultdict(list)
        self.alerts_history: Dict[str, List[Dict]] = defaultdict(list)
        self.research_history: Dict[str, List[Dict]] = defaultdict(list)
        self.tune_history: Dict[str, List[Dict]] = defaultdict(list)
        self.pending_operations: Dict[str, PendingOperation] = {}

        # Limits
        self.max_history = config.get("max_history", 1000)

    def record_metrics(self, agent_id: str, metrics: MetricsPayload):
        """Record metrics for agent."""
        history = self.metrics_history[agent_id]
        history.append(metrics)
        if len(history) > self.max_history:
            history.pop(0)

    def record_alert(self, agent_id: str, alert: Dict):
        history = self.alerts_history[agent_id]
        history.append({**alert, "timestamp": time.time()})
        if len(history) > 100:
            history.pop(0)

    def record_research(self, agent_id: str, result: Dict):
        history = self.research_history[agent_id]
        history.append({**result, "timestamp": time.time()})
        if len(history) > 100:
            history.pop(0)

    def record_tune(self, agent_id: str, tune: Dict):
        history = self.tune_history[agent_id]
        history.append({**tune, "timestamp": time.time()})
        if len(history) > 100:
            history.pop(0)

    def create_pending(self, correlation_id: str, timeout: float = 30) -> asyncio.Future:
        """Create a pending operation future."""
        future = asyncio.get_event_loop().create_future()
        self.pending_operations[correlation_id] = PendingOperation(
            correlation_id=correlation_id,
            future=future,
            created_at=time.time(),
            timeout=timeout,
        )
        return future

    def resolve_pending(self, correlation_id: str, result: Any):
        """Resolve a pending operation."""
        pending = self.pending_operations.pop(correlation_id, None)
        if pending and not pending.future.done():
            pending.future.set_result(result)

    async def wait_for_result(self, correlation_id: str, timeout: float = 30) -> Any:
        """Wait for a pending operation result."""
        future = self.create_pending(correlation_id, timeout)
        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            self.pending_operations.pop(correlation_id, None)
            return {"error": "Operation timeout", "correlation_id": correlation_id}

    def get_latest_metrics(self, agent_id: str) -> Optional[MetricsPayload]:
        history = self.metrics_history.get(agent_id)
        return history[-1] if history else None

    def get_metrics_summary(self, agent_id: str, window: int = 60) -> Dict[str, Any]:
        """Get metrics summary for time window."""
        history = self.metrics_history.get(agent_id, [])
        if not history:
            return {}

        now = time.time()
        recent = [m for m in history if now - m.timestamp < window]
        if not recent:
            return {}

        return {
            "cpu_avg": sum(m.cpu.total_utilization for m in recent) / len(recent),
            "gpu_avg": sum(m.gpu.utilization for m in recent) / len(recent),
            "memory_avg_mb": sum(m.memory.used_mb for m in recent) / len(recent),
            "fps_avg": sum(m.fps.current_fps for m in recent) / len(recent),
            "battery_avg": sum(m.battery.level for m in recent) / len(recent),
            "thermal_max": max(max(m.thermal.zones.values()) for m in recent if m.thermal.zones),
            "sample_count": len(recent),
        }

    def save_checkpoint(self, agent_id: str):
        """Save state checkpoint to disk."""
        checkpoint = {
            "agent_id": agent_id,
            "timestamp": time.time(),
            "metrics_count": len(self.metrics_history.get(agent_id, [])),
            "alerts_count": len(self.alerts_history.get(agent_id, [])),
            "research_count": len(self.research_history.get(agent_id, [])),
            "tune_count": len(self.tune_history.get(agent_id, [])),
        }
        path = self.state_dir / f"checkpoint_{agent_id}.json"
        with open(path, "w") as f:
            json.dump(checkpoint, f, indent=2)

    def load_checkpoint(self, agent_id: str) -> Dict:
        """Load state checkpoint from disk."""
        path = self.state_dir / f"checkpoint_{agent_id}.json"
        if path.exists():
            with open(path) as f:
                return json.load(f)
        return {}