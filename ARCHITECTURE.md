# Autonomous AI Agent Architecture for Mobile Performance Optimization & Real-Time Research

**Device Target**: Redmi 10C (fog) | Android 13 (API 33) | Snapdragon 680 | 4GB RAM | arm64-v8a
**Connection**: Wireless Debugging (ADB over TCP) `192.168.1.3:43197`
**Constraints**: No root, locked bootloader, user build, `ro.debuggable=0`, `ro.secure=1`

---

## 1. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ORCHESTRATOR (Host Machine)                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │  Planning   │  │  Scheduling │  │  State      │  │  Security   │        │
│  │  Engine     │  │  Coordinator│  │  Manager    │  │  Gateway    │        │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘        │
│         │                │                │                │                │
│         └────────────────┼────────────────┼────────────────┘                │
│                          ▼                                                │
│              ┌───────────────────────┐                                    │
│              │   ADB Transport Layer │                                    │
│              │   (Wireless TCP/SSL)  │                                    │
│              └───────────┬───────────┘                                    │
└──────────────────────────┼────────────────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        DEVICE AGENT (Termux + Native)                       │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                     CORE RUNTIME (Termux: Python/Node)              │   │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐       │   │
│  │  │  PerfMon   │  │  Graphics  │  │  Research  │  │  Browser   │       │   │
│  │  │  Engine    │  │  Tuner     │  │  Engine    │  │  Bridge    │       │   │
│  │  └─────┬──────┘ └─────┬──────┘ └─────┬──────┘ └─────┬──────┘       │   │
│  │        │              │              │              │               │   │
│  │  ┌─────┴──────────────┴──────────────┴──────────────┴──────┐       │   │
│  │  │                    ADAPTER LAYER                         │       │   │
│  │  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐       │       │   │
│  │  │  │  ADB    │ │  Termux │ │  Chrome │ │  System │       │       │   │
│  │  │  │  Shell  │ │  :API   │ │  DevTools│ │  Props  │       │       │   │
│  │  │  └─────────┘ └─────────┘ └─────────┘ └─────────┘       │       │   │
│  │  └──────────────────────────────────────────────────────────┘       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      NATIVE DAEMON (Optional, needs root)           │   │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐       │   │
│  │  │  CPU Gov   │  │  GPU Freq  │  │  Thermal   │  │  Memory    │       │   │
│  │  │  Control   │  │  Control   │  │  Mgmt      │  │  Compaction│       │   │
│  │  └────────────┘ └────────────┘ └────────────┘ └────────────┘       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Module Specifications

### 2.1 PerfMon Engine (`perfmon/`)
**Purpose**: Continuous system health & performance telemetry

| Component | Responsibility | Data Source | Frequency |
|-----------|---------------|-------------|-----------|
| `CpuMonitor` | Cluster freq, utilization, governor, temp | `/sys/devices/system/cpu/`, `thermal` | 1s |
| `GpuMonitor` | GPU freq, load, memory | `/sys/class/kgsl/kgsl-3d0/` | 1s |
| `MemoryMonitor` | PSS, USS, swap, zram, oom_score | `/proc/meminfo`, `/proc/<pid>/smaps` | 2s |
| `FpsMonitor` | SurfaceFlinger stats, jank, frame timeline | `dumpsys SurfaceFlinger`, `dumpsys gfxinfo` | Per frame |
| `BatteryMonitor` | Current, voltage, temp, health, charge rate | `dumpsys batterystats` | 5s |
| `NetworkMonitor` | Throughput, latency, signal, interface stats | `/proc/net/dev`, `ip -s link` | 2s |

**Output**: Structured JSONL stream → local buffer → orchestrator

### 2.2 Graphics Tuner (`graphics/`)
**Purpose**: Adaptive GPU/CPU tuning for target FPS & visual quality

| Strategy | Trigger | Action (No Root) | Action (Root) |
|----------|---------|------------------|---------------|
| `GameMode` | Foreground game detected | `cmd game set`, `settings put global game_driver_all_apps 1` | GPU freq lock, CPU governor `performance` |
| `ThermalThrottle` | Temp > 42°C | Reduce resolution, disable effects, limit FPS | CPU/GPU freq cap, thermal zone trip points |
| `BatterySaver` | Level < 20% | `settings put global low_power 1`, reduce refresh rate | Undervolt, core parking |
| `QualityBoost` | Stable < 38°C, plugged | Enable Vulkan, 4x MSAA, HDR | GPU max freq, display P3 gamut |

**No-Root Levers Available**:
- `cmd game mode <package> <mode>` (standard/performance/battery)
- `settings put global peak_refresh_rate <hz>`
- `settings put global min_refresh_rate <hz>`
- `setprop debug.gralloc.enable_fb_ubwc 1` (vendor dependent)
- `cmd thermalservice override-status <level>` (limited)

### 2.3 Research Engine (`research/`)
**Purpose**: Real-time web intelligence via Chrome + Termux

```
┌────────────────────────────────────────────────────────────┐
│                    RESEARCH PIPELINE                        │
│                                                             │
│  Query → Planner → [Chrome|Termux] → Extractor → Validator │
│                    ↓              ↓            ↓            │
│              Strategy        Executor      Normalizer       │
│              Selector        (CDP/Playwright)              │
│                                                             │
└────────────────────────────────────────────────────────────┘
```

| Module | Tech | Capability |
|--------|------|------------|
| `ChromeBridge` | Chrome DevTools Protocol (CDP) via `adb forward` | Headless-ish tabs, DOM access, network interception, screenshots |
| `TermuxExecutor` | Python/Node in Termux | Full HTTP stack, playwright, selenium, custom scrapers |
| `QueryPlanner` | LLM-guided | Decomposes research goal → sub-queries → source selection |
| `ContentExtractor` | Readability + custom | Article, product, price, spec extraction |
| `FactValidator` | Cross-reference + heuristic | Confidence scoring, source credibility |

**Chrome Connection**:
```bash
# On device (Termux)
chrome --remote-debugging-port=9222 --headless --no-sandbox --disable-gpu
# On host
adb forward tcp:9222 tcp:9222
# CDP WebSocket: ws://localhost:9222/devtools/browser/<id>
```

### 2.4 Browser Bridge (`browser/`)
**Purpose**: Chrome automation without root

| Feature | Implementation |
|---------|----------------|
| Tab management | CDP `Target.createTarget`, `Target.closeTarget` |
| Navigation | `Page.navigate`, wait for `Page.loadEventFired` |
| DOM interaction | `Runtime.evaluate` with `document.querySelector` |
| Screenshots | `Page.captureScreenshot` (base64) |
| Network log | `Network.enable`, `Network.requestWillBeSent` |
| Console logs | `Runtime.enable`, `Runtime.consoleAPICalled` |
| Cookies/storage | `Network.getAllCookies`, `Storage.get` |

### 2.5 Adapter Layer (`adapters/`)
**Purpose**: Unified interface over heterogeneous backends

```python
# adapters/base.py
class Adapter(ABC):
    @abstractmethod
    async def execute(self, command: str, args: dict) -> Result: ...

# adapters/adb_shell.py
class AdbShellAdapter(Adapter):
    async def execute(self, command, args):
        return await adb_shell(f"{command} {json.dumps(args)}")

# adapters/termux.py
class TermuxAdapter(Adapter):
    async def execute(self, command, args):
        return await termux_run(f"python -m {command}", args)

# adapters/chrome_cdp.py
class ChromeCdpAdapter(Adapter):
    async def execute(self, command, args):
        return await cdp_send(command, args)
```

---

## 3. Directory Structure

```
/home/itachi/android-automation/
├── ARCHITECTURE.md           # This file
├── config/
│   ├── device.yaml           # Device-specific caps, paths, limits
│   ├── thresholds.yaml       # Thermal, FPS, battery thresholds
│   └── targets.yaml          # Package names, URLs, selectors
├── src/
│   ├── orchestrator/         # Host-side coordinator
│   │   ├── main.py
│   │   ├── planner.py
│   │   ├── scheduler.py
│   │   ├── state_manager.py
│   │   └── security.py
│   ├── agent/                # Device-side runtime (Termux)
│   │   ├── __main__.py       # Entry point
│   │   ├── core/
│   │   │   ├── runtime.py
│   │   │   ├── message_bus.py
│   │   │   └── health.py
│   │   ├── perfmon/
│   │   │   ├── __init__.py
│   │   │   ├── cpu.py
│   │   │   ├── gpu.py
│   │   │   ├── memory.py
│   │   │   ├── fps.py
│   │   │   ├── battery.py
│   │   │   └── network.py
│   │   ├── graphics/
│   │   │   ├── __init__.py
│   │   │   ├── tuner.py
│   │   │   ├── strategies.py
│   │   │   └── gov_control.py
│   │   ├── research/
│   │   │   ├── __init__.py
│   │   │   ├── planner.py
│   │   │   ├── chrome_bridge.py
│   │   │   ├── termux_executor.py
│   │   │   ├── extractor.py
│   │   │   └── validator.py
│   │   ├── browser/
│   │   │   ├── __init__.py
│   │   │   ├── cdp_client.py
│   │   │   ├── tab_manager.py
│   │   │   └── dom.py
│   │   └── adapters/
│   │       ├── __init__.py
│   │       ├── base.py
│   │       ├── adb_shell.py
│   │       ├── termux.py
│   │       └── chrome_cdp.py
│   └── shared/
│       ├── protocol.py       # Message schemas (pydantic)
│       ├── logging.py
│       └── utils.py
├── scripts/
│   ├── deploy.sh             # Push & install on device
│   ├── start_agent.sh        # Launch agent in Termux
│   ├── start_chrome.sh       # Launch Chrome headless
│   └── tunnel.sh             # ADB forward/reverse setup
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── requirements/
│   ├── host.txt              # Orchestrator deps
│   ├── device.txt            # Termux deps (pip)
│   └── native.txt            # Optional native deps
└── docs/
    ├── ADB_COMMANDS.md
    ├── CHROME_CDP.md
    └── TERMUX_SETUP.md
```

---

## 4. Communication Protocol

### 4.1 Message Schema (JSON over WebSocket/TCP)

```python
# shared/protocol.py
from pydantic import BaseModel
from typing import Any, Optional
from enum import Enum
import time

class MessageType(str, Enum):
    # Control
    HEARTBEAT = "heartbeat"
    REGISTER = "register"
    SHUTDOWN = "shutdown"
    # Telemetry
    METRICS = "metrics"
    ALERT = "alert"
    # Commands
    EXECUTE = "execute"
    RESULT = "result"
    # Research
    QUERY = "query"
    RESEARCH_RESULT = "research_result"
    # Graphics
    TUNE_REQUEST = "tune_request"
    TUNE_APPLIED = "tune_applied"

class Envelope(BaseModel):
    msg_id: str
    msg_type: MessageType
    timestamp: float = time.time()
    source: str  # "orchestrator" | "agent"
    target: str  # "orchestrator" | "agent" | "broadcast"
    payload: dict
    correlation_id: Optional[str] = None

class MetricsPayload(BaseModel):
    cpu: dict
    gpu: dict
    memory: dict
    fps: dict
    battery: dict
    network: dict
    thermal: dict
```

### 4.2 Transport

| Layer | Implementation |
|-------|----------------|
| **Primary** | WebSocket over `adb forward tcp:8765 tcp:8765` (Termux `websockets` server) |
| **Fallback** | JSON Lines over `adb shell` stdin/stdout (for bootstrap) |
| **Chrome CDP** | Separate `adb forward tcp:9222 tcp:9222` |

---

## 5. Implementation Roadmap

### Phase 1: Foundation (Week 1)
- [ ] **Device config** - Capture all sysfs paths, props, limits for Redmi 10C
- [ ] **ADB transport** - Reliable `adb forward` + reconnection logic
- [ ] **Termux bootstrap** - Install Python, deps, verify `run-as` access
- [ ] **Message bus** - WebSocket server in Termux, client in orchestrator
- [ ] **Health check** - Heartbeat, auto-reconnect, capability negotiation

### Phase 2: PerfMon Engine (Week 1-2)
- [ ] `CpuMonitor` - Cluster freqs, governors, thermal zones
- [ ] `GpuMonitor` - KGSL sysfs, `dumpsys gpu`
- [ ] `MemoryMonitor` - PSS/USS per package, zram stats
- [ ] `FpsMonitor` - `SurfaceFlinger --latency`, `gfxinfo`
- [ ] `BatteryMonitor` - `batterystats`, charge rate calc
- [ ] Streaming JSONL → orchestrator dashboard

### Phase 3: Graphics Tuner (Week 2)
- [ ] Strategy engine - Rule-based + ML-ready interface
- [ ] GameMode integration - `cmd game` API
- [ ] Refresh rate control - `settings global peak/min_refresh_rate`
- [ ] Thermal response - Throttle detection → quality reduction
- [ ] Profile persistence - Per-package tuning profiles

### Phase 4: Research Engine (Week 2-3)
- [ ] **Chrome CDP Bridge** - Connect, tab lifecycle, navigation, DOM
- [ ] **Termux Executor** - Playwright/httpx in isolated env
- [ ] **Query Planner** - LLM (local or API) → sub-queries
- [ ] **Extractor** - Readability + CSS/XPath selectors
- [ ] **Validator** - Multi-source consensus, confidence scores

### Phase 5: Orchestration & Polish (Week 3-4)
- [ ] **Planner** - Goal → task graph → resource allocation
- [ ] **Scheduler** - Priority queue, thermal-aware, battery-aware
- [ ] **State Manager** - Persistent checkpoints, crash recovery
- [ ] **Security Gateway** - Command allowlist, rate limits, audit log
- [ ] **Dashboard** - Real-time metrics, research results, tuning history

---

## 6. Device-Specific Configuration (`config/device.yaml`)

```yaml
device:
  serial: "192.168.1.3:43197"
  model: "Redmi 10C"
  codename: "fog"
  brand: "Xiaomi"
  android_version: 13
  api_level: 33
  arch: "arm64-v8a"
  cpu_clusters:
    - id: 0
      cores: [0,1,2,3]
      type: "Cortex-A73"
      max_freq: 2400000
    - id: 1
      cores: [4,5,6,7]
      type: "Cortex-A53"
      max_freq: 1900000
  gpu:
    type: "Adreno 610"
    kgsl_path: "/sys/class/kgsl/kgsl-3d0"
    max_freq: 825000000
  thermal_zones:
    - name: "cpu-thermal"
      path: "/sys/class/thermal/thermal_zone0"
      trip_points: [45000, 55000, 65000, 75000, 85000]
    - name: "gpu-thermal"
      path: "/sys/class/thermal/thermal_zone1"
      trip_points: [45000, 55000, 65000, 75000]
  display:
    refresh_rates: [30, 60, 90]
    current: 90
    hdr: false
    wide_color: false
  battery:
    capacity_mah: 5000
    charge_max_ma: 1800000
  termux:
    home: "/data/data/com.termux/files/home"
    prefix: "/data/data/com.termux/files/usr"
    python: "/data/data/com.termux/files/usr/bin/python3"
    node: "/data/data/com.termux/files/usr/bin/node"
  chrome:
    package: "com.android.chrome"
    version: "119+"
    remote_debug_port: 9222
  capabilities:
    root: false
    bootloader_unlocked: false
    custom_recovery: false
    adb_wifi: true
    termux_api: true
    screenrecord: true
    screencap: true
    input_injection: true
    pm_uninstall_user: true
    settings_global: true
    cmd_game: true
```

---

## 7. Thresholds Configuration (`config/thresholds.yaml`)

```yaml
thermal:
  warning_c: 42
  throttle_c: 48
  critical_c: 55
  recovery_c: 38

fps:
  target: 60
  jank_threshold_ms: 16.67
  severe_jank_ms: 33.33
  min_acceptable: 30

battery:
  low_percent: 20
  critical_percent: 10
  charge_rate_min_ma: 500
  temp_max_c: 40

memory:
  pss_warning_mb: 2048
  pss_critical_mb: 3072
  available_min_mb: 512
  zram_usage_max_pct: 80

cpu:
  sustained_load_max_pct: 80
  freq_throttle_pct: 50

network:
  latency_warning_ms: 200
  throughput_min_mbps: 5
```

---

## 8. Deployment Scripts

### 8.1 `scripts/deploy.sh`
```bash
#!/usr/bin/env bash
set -euo pipefail

SERIAL="192.168.1.3:43197"
AGENT_DIR="/data/local/tmp/ai-agent"

echo "[1/5] Creating device directories..."
adb -s "$SERIAL" shell "mkdir -p $AGENT_DIR/{logs,config,state}"

echo "[2/5] Pushing config..."
adb -s "$SERIAL" push config/device.yaml "$AGENT_DIR/config/"
adb -s "$SERIAL" push config/thresholds.yaml "$AGENT_DIR/config/"

echo "[3/5] Installing Termux packages..."
adb -s "$SERIAL" shell "pm list packages | grep termux" || {
    echo "Termux not installed. Install from F-Droid first."
    exit 1
}

# Run inside Termux
adb -s "$SERIAL" shell "am start -n com.termux/.app.TermuxActivity"
sleep 2
adb -s "$SERIAL" shell "input text 'pkg update && pkg install -y python nodejs git openssh termux-api && pip install --upgrade pip websockets pydantic httpx playwright lxml cssselect readability-lxml && playwright install chromium' && input keyevent 66"

echo "[4/5] Pushing agent source..."
adb -s "$SERIAL" push src/agent/ "$AGENT_DIR/src/"

echo "[5/5] Setting permissions..."
adb -s "$SERIAL" shell "chmod +x $AGENT_DIR/src/__main__.py"

echo "Deploy complete. Run start_agent.sh next."
```

### 8.2 `scripts/start_agent.sh`
```bash
#!/usr/bin/env bash
SERIAL="192.168.1.3:43197"
AGENT_DIR="/data/local/tmp/ai-agent"

# Start WebSocket server in Termux
adb -s "$SERIAL" shell "
    export PATH=\$PATH:/data/data/com.termux/files/usr/bin
    cd $AGENT_DIR/src
    nohup python -m agent > $AGENT_DIR/logs/agent.log 2>&1 &
    echo \$! > $AGENT_DIR/agent.pid
"

# Forward WebSocket port
adb -s "$SERIAL" forward tcp:8765 tcp:8765

# Start Chrome headless with remote debugging
adb -s "$SERIAL" shell "
    am start -n com.android.chrome/com.google.android.apps.chrome.Main \
        --es 'args' '--remote-debugging-port=9222 --headless --no-sandbox --disable-gpu --disable-dev-shm-usage --user-data-dir=/data/local/tmp/chrome-profile'
"

# Forward CDP port
adb -s "$SERIAL" forward tcp:9222 tcp:9222

echo "Agent started. WebSocket: ws://localhost:8765 | CDP: http://localhost:9222"
```

### 8.3 `scripts/tunnel.sh`
```bash
#!/usr/bin/env bash
# All ADB port forwards in one place

SERIAL="192.168.1.3:43197"

# Agent WebSocket
adb -s "$SERIAL" forward --remove tcp:8765
adb -s "$SERIAL" forward tcp:8765 tcp:8765

# Chrome CDP
adb -s "$SERIAL" forward --remove tcp:9222
adb -s "$SERIAL" forward tcp:9222 tcp:9222

# Optional: Termux API
adb -s "$SERIAL" forward --remove tcp:8766
adb -s "$SERIAL" forward tcp:8766 tcp:8766

# Optional: Reverse forward (device → host)
adb -s "$SERIAL" reverse --remove tcp:8080
adb -s "$SERIAL" reverse tcp:8080 tcp:8080

echo "Tunnels established:"
adb -s "$SERIAL" forward --list
adb -s "$SERIAL" reverse --list
```

---

## 9. Orchestrator Entry Point (`src/orchestrator/main.py`)

```python
#!/usr/bin/env python3
"""
Orchestrator - Host-side coordinator for the mobile AI agent.
"""
import asyncio
import json
import signal
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

import websockets
from pydantic import BaseModel

from shared.protocol import Envelope, MessageType, MetricsPayload
from orchestrator.planner import Planner
from orchestrator.scheduler import Scheduler
from orchestrator.state_manager import StateManager
from orchestrator.security import SecurityGateway


@dataclass
class AgentConnection:
    websocket: websockets.WebSocketServerProtocol
    device_info: dict
    capabilities: dict
    last_heartbeat: float


class Orchestrator:
    def __init__(self, config_path: Path):
        self.config = self._load_config(config_path)
        self.agents: Dict[str, AgentConnection] = {}
        self.planner = Planner(self.config)
        self.scheduler = Scheduler(self.config)
        self.state = StateManager(self.config)
        self.security = SecurityGateway(self.config)
        self.running = False

    async def start(self, host: str = "0.0.0.0", port: int = 8765):
        self.running = True
        async with websockets.serve(self._handle_connection, host, port):
            print(f"Orchestrator listening on ws://{host}:{port}")
            await asyncio.Future()  # Run forever

    async def _handle_connection(self, ws: websockets.WebSocketServerProtocol):
        agent_id = str(uuid.uuid4())[:8]
        print(f"Agent connected: {agent_id}")

        try:
            async for message in ws:
                envelope = Envelope.parse_raw(message)
                await self._route_message(agent_id, envelope, ws)
        except websockets.ConnectionClosed:
            pass
        finally:
            self.agents.pop(agent_id, None)
            print(f"Agent disconnected: {agent_id}")

    async def _route_message(self, agent_id: str, envelope: Envelope, ws: websockets.WebSocketServerProtocol):
        # Security check
        if not self.security.check(envelope):
            await self._send(ws, Envelope(
                msg_id=str(uuid.uuid4()),
                msg_type=MessageType.RESULT,
                source="orchestrator",
                target=agent_id,
                payload={"error": "Command rejected by security policy"},
                correlation_id=envelope.msg_id
            ))
            return

        # Route by type
        handlers = {
            MessageType.REGISTER: self._handle_register,
            MessageType.HEARTBEAT: self._handle_heartbeat,
            MessageType.METRICS: self._handle_metrics,
            MessageType.ALERT: self._handle_alert,
            MessageType.RESULT: self._handle_result,
            MessageType.RESEARCH_RESULT: self._handle_research_result,
            MessageType.TUNE_APPLIED: self._handle_tune_applied,
        }

        handler = handlers.get(envelope.msg_type)
        if handler:
            await handler(agent_id, envelope, ws)
        else:
            print(f"Unknown message type: {envelope.msg_type}")

    async def _handle_register(self, agent_id: str, envelope: Envelope, ws):
        self.agents[agent_id] = AgentConnection(
            websocket=ws,
            device_info=envelope.payload.get("device_info", {}),
            capabilities=envelope.payload.get("capabilities", {}),
            last_heartbeat=asyncio.get_event_loop().time()
        )
        # Send config
        await self._send(ws, Envelope(
            msg_id=str(uuid.uuid4()),
            msg_type=MessageType.EXECUTE,
            source="orchestrator",
            target=agent_id,
            payload={"command": "configure", "args": self.config}
        ))

    async def _handle_heartbeat(self, agent_id: str, envelope: Envelope, ws):
        if agent_id in self.agents:
            self.agents[agent_id].last_heartbeat = asyncio.get_event_loop().time()

    async def _handle_metrics(self, agent_id: str, envelope: Envelope, ws):
        metrics = MetricsPayload(**envelope.payload)
        self.state.record_metrics(agent_id, metrics)
        # Scheduler decides on tuning actions
        actions = self.scheduler.evaluate(metrics)
        for action in actions:
            await self._send(ws, Envelope(
                msg_id=str(uuid.uuid4()),
                msg_type=MessageType.TUNE_REQUEST,
                source="orchestrator",
                target=agent_id,
                payload=action
            ))

    # ... other handlers ...

    async def _send(self, ws, envelope: Envelope):
        await ws.send(envelope.json())


async def main():
    orchestrator = Orchestrator(Path("config/orchestrator.yaml"))
    
    # Graceful shutdown
    loop = asyncio.get_event_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(orchestrator.shutdown()))

    await orchestrator.start()


if __name__ == "__main__":
    asyncio.run(main())
```

---

## 10. Agent Entry Point (`src/agent/__main__.py`)

```python
#!/usr/bin/env python3
"""
Device Agent - Runs on Android device in Termux.
"""
import asyncio
import json
import os
import signal
import sys
import uuid
from pathlib import Path

import websockets
from pydantic import BaseModel

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from shared.protocol import Envelope, MessageType
from agent.core.runtime import AgentRuntime
from agent.core.message_bus import MessageBus
from agent.core.health import HealthMonitor
from agent.perfmon import PerfMonEngine
from agent.graphics import GraphicsTuner
from agent.research import ResearchEngine
from agent.browser import BrowserBridge
from agent.adapters import AdbShellAdapter, TermuxAdapter, ChromeCdpAdapter


class DeviceAgent:
    def __init__(self, config_path: Path):
        self.config = self._load_config(config_path)
        self.runtime = AgentRuntime(self.config)
        self.message_bus = MessageBus()
        self.health = HealthMonitor(self.config)
        
        # Initialize adapters
        self.adapters = {
            "adb": AdbShellAdapter(),
            "termux": TermuxAdapter(),
            "chrome": ChromeCdpAdapter(self.config.chrome.remote_debug_port),
        }
        
        # Initialize engines
        self.perfmon = PerfMonEngine(self.config, self.adapters)
        self.graphics = GraphicsTuner(self.config, self.adapters)
        self.research = ResearchEngine(self.config, self.adapters)
        self.browser = BrowserBridge(self.config, self.adapters)

        self.agent_id = str(uuid.uuid4())[:8]
        self.websocket: Optional[websockets.WebSocketClientProtocol] = None
        self.running = False

    async def start(self, orchestrator_ws: str = "ws://localhost:8765"):
        self.running = True
        
        # Connect to orchestrator
        self.websocket = await websockets.connect(orchestrator_ws)
        print(f"Connected to orchestrator as {self.agent_id}")
        
        # Register
        await self._send(Envelope(
            msg_id=str(uuid.uuid4()),
            msg_type=MessageType.REGISTER,
            source="agent",
            target="orchestrator",
            payload={
                "agent_id": self.agent_id,
                "device_info": self.config.device.dict(),
                "capabilities": self.config.capabilities.dict()
            }
        ))
        
        # Start background tasks
        tasks = [
            asyncio.create_task(self._receive_loop()),
            asyncio.create_task(self._heartbeat_loop()),
            asyncio.create_task(self.perfmon.start()),
            asyncio.create_task(self.health.start()),
        ]
        
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _receive_loop(self):
        async for message in self.websocket:
            envelope = Envelope.parse_raw(message)
            await self._dispatch(envelope)

    async def _dispatch(self, envelope: Envelope):
        handlers = {
            MessageType.EXECUTE: self._handle_execute,
            MessageType.TUNE_REQUEST: self._handle_tune_request,
            MessageType.QUERY: self._handle_query,
            MessageType.SHUTDOWN: self._handle_shutdown,
        }
        
        handler = handlers.get(envelope.msg_type)
        if handler:
            await handler(envelope)
        else:
            print(f"Unhandled message type: {envelope.msg_type}")

    async def _handle_execute(self, envelope: Envelope):
        command = envelope.payload.get("command")
        args = envelope.payload.get("args", {})
        
        if command == "configure":
            self.config.update(args)
            await self._send(Envelope(
                msg_id=str(uuid.uuid4()),
                msg_type=MessageType.RESULT,
                source="agent",
                target="orchestrator",
                payload={"status": "configured"},
                correlation_id=envelope.msg_id
            ))
        # ... other commands ...

    async def _handle_tune_request(self, envelope: Envelope):
        result = await self.graphics.apply_tune(envelope.payload)
        await self._send(Envelope(
            msg_id=str(uuid.uuid4()),
            msg_type=MessageType.TUNE_APPLIED,
            source="agent",
            target="orchestrator",
            payload=result,
            correlation_id=envelope.msg_id
        ))

    async def _handle_query(self, envelope: Envelope):
        query = envelope.payload.get("query")
        result = await self.research.execute(query)
        await self._send(Envelope(
            msg_id=str(uuid.uuid4()),
            msg_type=MessageType.RESEARCH_RESULT,
            source="agent",
            target="orchestrator",
            payload=result,
            correlation_id=envelope.msg_id
        ))

    async def _heartbeat_loop(self):
        while self.running:
            await asyncio.sleep(10)
            if self.websocket:
                await self._send(Envelope(
                    msg_id=str(uuid.uuid4()),
                    msg_type=MessageType.HEARTBEAT,
                    source="agent",
                    target="orchestrator",
                    payload={"health": self.health.get_status()}
                ))

    async def _send(self, envelope: Envelope):
        if self.websocket:
            await self.websocket.send(envelope.json())

    async def shutdown(self):
        self.running = False
        if self.websocket:
            await self.websocket.close()


async def main():
    config_path = Path(os.environ.get("AGENT_CONFIG", "/data/local/tmp/ai-agent/config/device.yaml"))
    agent = DeviceAgent(config_path)
    
    loop = asyncio.get_event_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(agent.shutdown()))
    
    await agent.start()


if __name__ == "__main__":
    asyncio.run(main())
```

---

## 11. Requirements

### `requirements/host.txt`
```
websockets==12.0
pydantic==2.5
pyyaml==6.0
asyncio-mqtt==0.11
rich==13.7
textual==0.44
```

### `requirements/device.txt`
```
websockets==12.0
pydantic==2.5
pyyaml==6.0
httpx==0.26
playwright==1.40
lxml==4.9
cssselect==1.2
readability-lxml==0.8
beautifulsoup4==4.12
aiofiles==23.2
psutil==5.9
```

---

## 12. Next Immediate Actions

```bash
# 1. Verify Termux environment
adb -s 192.168.1.3:43197 shell "am start -n com.termux/.app.TermuxActivity"
# In Termux: pkg update && pkg install python nodejs git termux-api

# 2. Create project structure
mkdir -p /home/itachi/android-automation/{config,src/{orchestrator,agent/{core,perfmon,graphics,research,browser,adapters},shared},scripts,tests,requirements,docs}

# 3. Save configs
# (device.yaml, thresholds.yaml from above)

# 4. Deploy and test connectivity
./scripts/deploy.sh
./scripts/tunnel.sh
./scripts/start_agent.sh

# 5. Verify WebSocket connection
# On host: python -c "import websockets, asyncio; asyncio.run(websockets.connect('ws://localhost:8765'))"
```

---

## 13. Monetization Path (Post-MVP)

| Product Tier | Features | Target Price |
|--------------|----------|--------------|
| **Device Farm API** | Multi-device orchestration, session recording, REST API | $200-500/mo per 10 devices |
| **Automation Cloud** | Visual flow builder, scheduling, webhooks, team workspace | $99-299/mo per seat |
| **Testing Agent** | Auto-exploration, crash detection, performance regression | $500-2000/mo per app |
| **Research Agent** | Competitive intel, price monitoring, trend detection | $300-1000/mo |
| **Enterprise** | On-prem, SSO, audit logs, custom models, SLA | $5000+/mo |

---

**Status**: Architecture complete. Ready for Phase 1 implementation.
**Estimated MVP**: 3-4 weeks (1 dev, part-time)
**Risk**: No root limits GPU/CPU control depth; mitigated by GameMode API + thermal-aware scheduling.