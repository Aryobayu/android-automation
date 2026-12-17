# Autonomous AI Agent for Mobile Performance Optimization & Real-Time Research

**Target Device**: Redmi 10C (fog) | Android 13 | Snapdragon 680 | 4GB RAM
**Connection**: Wireless Debugging (ADB over TCP) `192.168.1.3:43197`
**Constraints**: No root, locked bootloader, user build

---

## Architecture Overview

```
Host (Orchestrator) ←── WebSocket/ADB ──→ Device (Termux Agent) ←── CDP ──→ Chrome Headless
                                                          ↓
                                                    System APIs (ADB Shell)
```

### Core Capabilities

| Module | Function | Status |
|--------|----------|--------|
| **PerfMon Engine** | CPU/GPU/Memory/FPS/Battery/Network/Thermal telemetry | ✅ Implemented |
| **Graphics Tuner** | Adaptive GameMode, refresh rate, thermal throttling, battery saver | ✅ Implemented |
| **Research Engine** | Real-time web scraping via Chrome CDP + Termux (httpx/Playwright) | ✅ Implemented |
| **Browser Bridge** | High-level Chrome automation (navigate, click, type, screenshot, evaluate) | ✅ Implemented |
| **Orchestrator** | Planning, scheduling, state management, security gateway | ✅ Implemented |
| **Dashboard** | Real-time Textual TUI for monitoring | ✅ Implemented |

---

## Quick Start

### 1. Prerequisites

**Host Machine:**
```bash
# Python 3.10+
pip install -r requirements/host.txt

# ADB with wireless debugging support
# Android SDK Platform Tools
```

**Device (Redmi 10C):**
- Android 13+
- Wireless Debugging enabled (Settings → Developer Options → Wireless Debugging)
- Termux installed from F-Droid: https://f-droid.org/packages/com.termux/
- Chrome 119+ installed

### 2. Device Setup

```bash
# Pair with device (one-time)
adb pair 192.168.1.3:43197  # Use pairing code from device

# Connect
adb connect 192.168.1.3:43197

# Verify
adb devices
# Should show: 192.168.1.3:43197	device
```

### 3. Deploy Agent

```bash
# Make scripts executable
chmod +x scripts/*.sh

# Deploy configs and source
./scripts/deploy.sh

# Open Termux app and run the printed pip/playwright commands:
# pkg update && pkg install -y python nodejs git openssh termux-api
# pip install websockets pydantic pyyaml httpx playwright lxml cssselect readability-lxml beautifulsoup4 aiofiles psutil
# playwright install chromium
```

### 4. Start System

```bash
# Terminal 1: Start tunnels
./scripts/tunnel.sh

# Terminal 2: Start agent on device
./scripts/start_agent.sh

# Terminal 3: Start orchestrator
python -m src.orchestrator.main

# Terminal 4 (optional): Start dashboard
python -c "from src.orchestrator.dashboard import run_dashboard; import asyncio; from src.orchestrator.main import Orchestrator; from pathlib import Path; o = Orchestrator(Path('config/orchestrator.yaml')); asyncio.run(run_dashboard(o))"
```

---

## Usage Examples

### Basic Commands (via Orchestrator API)

```python
import asyncio
from src.orchestrator.main import Orchestrator
from pathlib import Path

async def main():
    orch = Orchestrator(Path("config/orchestrator.yaml"))
    
    # Start orchestrator in background
    asyncio.create_task(orch.start())
    await asyncio.sleep(2)  # Wait for agent connection
    
    # List connected agents
    agents = orch.list_agents()
    print(f"Connected agents: {agents}")
    
    if agents:
        agent_id = agents[0]["agent_id"]
        
        # Execute ADB command
        result = await orch.execute_command(agent_id, "getprop", {"key": "ro.product.model"})
        print(f"Model: {result}")
        
        # Research query
        research = await orch.query_research(agent_id, "Redmi 10C specifications price")
        print(f"Research: {research}")
        
        # Graphics tuning
        tune = await orch.request_tune(agent_id, "game_mode", game_mode="performance")
        print(f"Tune: {tune}")

asyncio.run(main())
```

### Direct Agent Communication

```python
import websockets
import asyncio
import json
from shared.protocol import create_envelope, MessageType

async def direct_control():
    async with websockets.connect("ws://localhost:8765") as ws:
        # Send research query
        msg = create_envelope(
            MessageType.QUERY,
            "external",
            "agent_id_here",  # Get from orch.list_agents()
            {"query": "best budget phone 2024", "mode": "auto"}
        )
        await ws.send(msg.json())
        
        # Receive result
        response = await ws.recv()
        print(json.loads(response))

asyncio.run(direct_control())
```

### Chrome Automation

```python
from agent.browser import BrowserBridge
from agent.adapters import ChromeCdpAdapter

async def chrome_example():
    chrome = ChromeCdpAdapter({"port": 9222})
    await chrome.connect()
    
    browser = BrowserBridge(None, {"chrome": chrome})
    await browser.initialize()
    
    # Navigate and extract
    result = await browser.navigate_and_extract("https://www.gsmarena.com/xiaomi_redmi_10c-11866.php")
    print(f"Title: {result.get('title')}")
    print(f"Content length: {len(result.get('content', ''))}")
    
    # Screenshot
    screenshot = await browser.screenshot(result['tab_id'])
    # screenshot['screenshot'] is base64 PNG
    
    # Click and type
    await browser.click(tab_id, "button.search")
    await browser.type_text(tab_id, "input.search", "Redmi 10C")
```

---

## Configuration

### Device Config (`config/device.yaml`)
- Hardware specs (CPU clusters, GPU, thermal zones)
- Paths for Termux, Chrome
- Capability flags

### Thresholds (`config/thresholds.yaml`)
- Thermal: warning/throttle/critical/recovery temperatures
- FPS: target, jank thresholds, minimum acceptable
- Battery: low/critical percentages, temperature limits
- Memory: PSS warnings, available minimums
- CPU: sustained load limits

### Orchestrator (`config/orchestrator.yaml`)
- Network ports, state directory
- Security policies (allowlist, rate limits)
- Scheduler intervals
- Dashboard settings

---

## No-Root Tuning Levers (What Works)

| Lever | Command | Effect |
|-------|---------|--------|
| Game Mode | `cmd game mode <pkg> performance\|standard\|battery` | Per-app CPU/GPU hints |
| Refresh Rate | `settings put global peak_refresh_rate 90` | Max display refresh |
| Min Refresh | `settings put global min_refresh_rate 60` | Min display refresh |
| Thermal Override | `cmd thermalservice override-status <0-2>` | Fake thermal state |
| Debloat | `pm uninstall --user 0 <pkg>` | Remove bloatware |
| App Ops | `cmd appops set <pkg> <perm> allow\|ignore` | Permission control |

---

## Monetization Path

| Product | Target | Price |
|---------|--------|-------|
| **Device Farm API** | CI/CD, app testing | $200-500/mo per 10 devices |
| **Automation Cloud** | No-code mobile automation | $99-299/mo per seat |
| **Testing Agent** | Auto-exploration, crash detection | $500-2000/mo per app |
| **Research Agent** | Competitive intel, price monitoring | $300-1000/mo |
| **Enterprise** | On-prem, SSO, custom models | $5000+/mo |

---

## Project Structure

```
android-automation/
├── ARCHITECTURE.md          # Full architecture specification
├── README.md                # This file
├── config/
│   ├── device.yaml          # Device-specific configuration
│   ├── thresholds.yaml      # Tuning thresholds
│   └── orchestrator.yaml    # Orchestrator settings
├── src/
│   ├── orchestrator/        # Host-side coordinator
│   │   ├── main.py          # WebSocket server, message routing
│   │   ├── planner.py       # Goal → task graph
│   │   ├── scheduler.py     # Metrics → tune actions
│   │   ├── state_manager.py # Persistence, history
│   │   ├── security.py      # Allowlist, rate limits, audit
│   │   └── dashboard.py     # Textual TUI dashboard
│   ├── agent/               # Device-side runtime (Termux)
│   │   ├── __main__.py      # Entry point
│   │   ├── core/            # Runtime, message bus, health
│   │   ├── perfmon/         # CPU, GPU, Memory, FPS, Battery, Network, Thermal
│   │   ├── graphics/        # Adaptive tuning engine
│   │   ├── research/        # Query planning, Chrome/Termux execution
│   │   ├── browser/         # CDP high-level wrapper
│   │   └── adapters/        # ADB, Termux, Chrome CDP adapters
│   └── shared/
│       └── protocol.py      # Message schemas (Pydantic)
├── scripts/
│   ├── deploy.sh            # Push configs & source to device
│   ├── start_agent.sh       # Launch agent + Chrome headless
│   └── tunnel.sh            # ADB port forwards
├── requirements/
│   ├── host.txt             # Orchestrator dependencies
│   └── device.txt           # Termux dependencies
└── tests/
```

---

## Development

### Running Tests
```bash
# Unit tests
python -m pytest tests/unit -v

# Integration tests (requires device)
python -m pytest tests/integration -v
```

### Adding New Monitors
1. Add collector method to `PerfMonEngine`
2. Add metric model to `shared/protocol.py`
3. Add threshold to `config/thresholds.yaml`
4. Add evaluation logic to `Scheduler`

### Adding New Tuning Strategies
1. Add profile to `GraphicsTuner.PROFILES`
2. Implement `_apply_profile` logic
3. Add evaluation to `Scheduler`

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `adb: device unauthorized` | Re-pair: `adb pair <ip>:<port>` |
| `WebSocket connection failed` | Check `./scripts/tunnel.sh` ran, port 8765 forwarded |
| `Chrome CDP not accessible` | Verify Chrome started: `adb shell ps \| grep chrome`, port 9222 forwarded |
| `Termux command not found` | Run pip install commands in Termux app manually |
| `Permission denied` | Some commands need `adb shell` not `run-as`; check adapter |
| `Agent disconnects` | Check `adb shell cat /data/local/tmp/ai-agent/logs/agent.log` |

---

## License

Proprietary - Built for commercial deployment.# Test CI/CD
