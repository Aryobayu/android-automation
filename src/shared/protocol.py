"""
Shared message protocol between orchestrator and device agent.
Uses dataclasses instead of pydantic to avoid Rust compilation issues on Android.
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional


class MessageType(str, Enum):
    # Control
    HEARTBEAT = "heartbeat"
    REGISTER = "register"
    SHUTDOWN = "shutdown"
    CONFIGURE = "configure"

    # Telemetry
    METRICS = "metrics"
    ALERT = "alert"

    # Commands
    EXECUTE = "execute"
    RESULT = "result"

    # Research
    QUERY = "query"
    RESEARCH_RESULT = "research_result"

    # Graphics tuning
    TUNE_REQUEST = "tune_request"
    TUNE_APPLIED = "tune_applied"

    # Browser
    BROWSER_COMMAND = "browser_command"
    BROWSER_RESULT = "browser_result"


@dataclass
class Envelope:
    msg_id: str = field(default_factory=lambda: str(uuid.uuid4())[:16])
    msg_type: MessageType = MessageType.REGISTER
    timestamp: float = field(default_factory=time.time)
    source: str = ""  # "orchestrator" | "agent"
    target: str = ""  # "orchestrator" | "agent" | "broadcast"
    payload: Dict[str, Any] = field(default_factory=dict)
    correlation_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["msg_type"] = self.msg_type.value if isinstance(self.msg_type, MessageType) else self.msg_type
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Envelope":
        mt = d.get("msg_type")
        if isinstance(mt, str):
            try:
                d = dict(d)
                d["msg_type"] = MessageType(mt)
            except ValueError:
                d["msg_type"] = MessageType.REGISTER
        return cls(**d)

    @classmethod
    def from_json(cls, s: str) -> "Envelope":
        return cls.from_dict(json.loads(s))


# ===== Payload Models (simple dataclasses) =====

@dataclass
class CpuMetrics:
    clusters: List[Dict[str, Any]] = field(default_factory=list)
    total_utilization: float = 0.0
    governor: str = ""
    temperatures: List[int] = field(default_factory=list)


@dataclass
class GpuMetrics:
    frequency: int = 0
    max_frequency: int = 0
    utilization: float = 0.0
    temperature: int = 0
    memory_used: int = 0
    memory_total: int = 0


@dataclass
class MemoryMetrics:
    total_mb: int = 0
    available_mb: int = 0
    used_mb: int = 0
    zram_used_mb: int = 0
    zram_total_mb: int = 0
    pss_by_package: Dict[str, int] = field(default_factory=dict)


@dataclass
class FpsMetrics:
    current_fps: float = 0.0
    target_fps: int = 60
    jank_count: int = 0
    severe_jank_count: int = 0
    frame_times_ms: List[float] = field(default_factory=list)


@dataclass
class BatteryMetrics:
    level: int = 0
    status: str = "unknown"
    health: str = "unknown"
    temperature_c: float = 0.0
    voltage_mv: int = 0
    current_ma: int = 0
    charge_rate_ma: int = 0


@dataclass
class NetworkMetrics:
    interfaces: Dict[str, Dict[str, int]] = field(default_factory=dict)
    latency_ms: Optional[float] = None
    throughput_mbps: Optional[float] = None


@dataclass
class ThermalMetrics:
    zones: Dict[str, int] = field(default_factory=dict)
    throttling: bool = False


@dataclass
class MetricsPayload:
    cpu: CpuMetrics = field(default_factory=CpuMetrics)
    gpu: GpuMetrics = field(default_factory=GpuMetrics)
    memory: MemoryMetrics = field(default_factory=MemoryMetrics)
    fps: FpsMetrics = field(default_factory=FpsMetrics)
    battery: BatteryMetrics = field(default_factory=BatteryMetrics)
    network: NetworkMetrics = field(default_factory=NetworkMetrics)
    thermal: ThermalMetrics = field(default_factory=ThermalMetrics)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cpu": asdict(self.cpu),
            "gpu": asdict(self.gpu),
            "memory": asdict(self.memory),
            "fps": asdict(self.fps),
            "battery": asdict(self.battery),
            "network": asdict(self.network),
            "thermal": asdict(self.thermal),
            "timestamp": self.timestamp,
        }


@dataclass
class AlertPayload:
    level: str = "warning"
    category: str = "thermal"
    message: str = ""
    value: float = 0.0
    threshold: float = 0.0


@dataclass
class ExecutePayload:
    command: str = ""
    args: Dict[str, Any] = field(default_factory=dict)
    adapter: str = "adb"


@dataclass
class ResultPayload:
    success: bool = False
    data: Any = None
    error: Optional[str] = None
    execution_time_ms: float = 0.0


@dataclass
class TuneRequestPayload:
    strategy: str = ""
    target_package: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0


@dataclass
class TuneAppliedPayload:
    strategy: str = ""
    applied: bool = False
    changes: Dict[str, Any] = field(default_factory=dict)
    previous_state: Dict[str, Any] = field(default_factory=dict)


@dataclass
class QueryPayload:
    query: str = ""
    mode: str = "auto"
    max_sources: int = 5
    depth: int = 2
    extract_schema: Optional[Dict[str, Any]] = None


@dataclass
class ResearchResultPayload:
    query: str = ""
    summary: str = ""
    sources: List[Dict[str, Any]] = field(default_factory=list)
    extracted_data: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    execution_time_ms: float = 0.0


@dataclass
class BrowserCommandPayload:
    action: str = ""
    target: Optional[str] = None
    args: Dict[str, Any] = field(default_factory=dict)
    tab_id: Optional[str] = None


@dataclass
class BrowserResultPayload:
    success: bool = False
    data: Any = None
    error: Optional[str] = None
    tab_id: Optional[str] = None


# ===== Helper Functions =====

def create_envelope(
    msg_type: MessageType,
    source: str,
    target: str,
    payload: Dict[str, Any],
    correlation_id: Optional[str] = None
) -> Envelope:
    return Envelope(
        msg_type=msg_type,
        source=source,
        target=target,
        payload=payload,
        correlation_id=correlation_id
    )


def create_heartbeat(source: str, target: str, health: Dict[str, Any]) -> Envelope:
    return create_envelope(
        MessageType.HEARTBEAT,
        source,
        target,
        {"health": health}
    )


def create_metrics(source: str, target: str, metrics: MetricsPayload) -> Envelope:
    return create_envelope(
        MessageType.METRICS,
        source,
        target,
        metrics.to_dict()
    )


def create_execute(source: str, target: str, command: str, args: Dict[str, Any], adapter: str = "adb") -> Envelope:
    return create_envelope(
        MessageType.EXECUTE,
        source,
        target,
        {"command": command, "args": args, "adapter": adapter}
    )


def create_result(correlation_id: str, source: str, target: str, success: bool, data: Any = None, error: str = None, exec_time: float = 0) -> Envelope:
    return create_envelope(
        MessageType.RESULT,
        source,
        target,
        {"success": success, "data": data, "error": error, "execution_time_ms": exec_time},
        correlation_id
    )