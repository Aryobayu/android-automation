"""
Shared message protocol between orchestrator and device agent.
"""
from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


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


class Envelope(BaseModel):
    msg_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:16])
    msg_type: MessageType
    timestamp: float = Field(default_factory=time.time)
    source: str  # "orchestrator" | "agent"
    target: str  # "orchestrator" | "agent" | "broadcast"
    payload: Dict[str, Any] = Field(default_factory=dict)
    correlation_id: Optional[str] = None


# ===== Payload Models =====

class CpuMetrics(BaseModel):
    clusters: List[Dict[str, Any]]
    total_utilization: float
    governor: str
    temperatures: List[int]


class GpuMetrics(BaseModel):
    frequency: int
    max_frequency: int
    utilization: float
    temperature: int
    memory_used: int
    memory_total: int


class MemoryMetrics(BaseModel):
    total_mb: int
    available_mb: int
    used_mb: int
    zram_used_mb: int
    zram_total_mb: int
    pss_by_package: Dict[str, int]


class FpsMetrics(BaseModel):
    current_fps: float
    target_fps: int
    jank_count: int
    severe_jank_count: int
    frame_times_ms: List[float]


class BatteryMetrics(BaseModel):
    level: int
    status: str  # charging, discharging, full, not_charging
    health: str
    temperature_c: float
    voltage_mv: int
    current_ma: int
    charge_rate_ma: int


class NetworkMetrics(BaseModel):
    interfaces: Dict[str, Dict[str, int]]
    latency_ms: Optional[float]
    throughput_mbps: Optional[float]


class ThermalMetrics(BaseModel):
    zones: Dict[str, int]
    throttling: bool


class MetricsPayload(BaseModel):
    cpu: CpuMetrics
    gpu: GpuMetrics
    memory: MemoryMetrics
    fps: FpsMetrics
    battery: BatteryMetrics
    network: NetworkMetrics
    thermal: ThermalMetrics
    timestamp: float = Field(default_factory=time.time)


class AlertPayload(BaseModel):
    level: str  # warning, critical
    category: str  # thermal, battery, memory, fps, network
    message: str
    value: float
    threshold: float


class ExecutePayload(BaseModel):
    command: str
    args: Dict[str, Any] = Field(default_factory=dict)
    adapter: str = "adb"  # adb, termux, chrome


class ResultPayload(BaseModel):
    success: bool
    data: Any = None
    error: Optional[str] = None
    execution_time_ms: float


class TuneRequestPayload(BaseModel):
    strategy: str  # game_mode, thermal_throttle, battery_saver, quality_boost
    target_package: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    priority: int = 0


class TuneAppliedPayload(BaseModel):
    strategy: str
    applied: bool
    changes: Dict[str, Any]
    previous_state: Dict[str, Any]


class QueryPayload(BaseModel):
    query: str
    mode: str = "auto"  # auto, chrome, termux
    max_sources: int = 5
    depth: int = 2
    extract_schema: Optional[Dict[str, Any]] = None


class ResearchResultPayload(BaseModel):
    query: str
    summary: str
    sources: List[Dict[str, Any]]
    extracted_data: Dict[str, Any]
    confidence: float
    execution_time_ms: float


class BrowserCommandPayload(BaseModel):
    action: str  # navigate, click, type, screenshot, evaluate, wait
    target: Optional[str] = None  # selector, url, js code
    args: Dict[str, Any] = Field(default_factory=dict)
    tab_id: Optional[str] = None


class BrowserResultPayload(BaseModel):
    success: bool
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
        metrics.dict()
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