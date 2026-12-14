#!/usr/bin/env python3
"""
Device Agent Entry Point - Runs on Android device in Termux.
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

from shared.protocol import Envelope, MessageType, create_envelope, create_heartbeat
from agent.core.runtime import AgentRuntime
from agent.core.message_bus import MessageBus
from agent.core.health import HealthMonitor
from agent.perfmon import PerfMonEngine
from agent.graphics import GraphicsTuner
from agent.research import ResearchEngine
from agent.browser import BrowserBridge
from agent.adapters import AdbShellAdapter, TermuxAdapter, ChromeCdpAdapter


class DeviceAgent:
    """Main device agent class."""

    def __init__(self, config_path: Path):
        self.config = self._load_config(config_path)
        self.runtime = AgentRuntime(self.config)
        self.message_bus = MessageBus()
        self.health = HealthMonitor(self.config)
        
        # Initialize adapters
        self.adapters = {
            "adb": AdbShellAdapter(self.runtime.get_adapter_config("adb")),
            "termux": TermuxAdapter(self.runtime.get_adapter_config("termux")),
            "chrome": ChromeCdpAdapter(self.runtime.get_adapter_config("chrome")),
        }
        
        # Initialize engines
        self.perfmon = PerfMonEngine(self.config, self.adapters)
        self.graphics = GraphicsTuner(self.config, self.adapters)
        self.research = ResearchEngine(self.config, self.adapters)
        self.browser = BrowserBridge(self.config, self.adapters)

        self.agent_id = str(uuid.uuid4())[:8]
        self.websocket = None
        self.running = False

    def _load_config(self, config_path: Path):
        import yaml
        with open(config_path) as f:
            return yaml.safe_load(f)

    async def start(self, orchestrator_ws: str = "ws://localhost:8765"):
        self.running = True
        
        # Connect to orchestrator
        print(f"[{self.agent_id}] Connecting to orchestrator at {orchestrator_ws}...")
        try:
            self.websocket = await websockets.connect(orchestrator_ws)
            print(f"[{self.agent_id}] Connected!")
        except Exception as e:
            print(f"[{self.agent_id}] Connection failed: {e}")
            return

        # Register
        await self._send(create_envelope(
            MessageType.REGISTER,
            "agent",
            "orchestrator",
            {
                "agent_id": self.agent_id,
                "device_info": self.config.get("device", {}),
                "capabilities": self.config.get("capabilities", {}),
            }
        ))

        # Start background tasks
        tasks = [
            asyncio.create_task(self._receive_loop()),
            asyncio.create_task(self._heartbeat_loop()),
            asyncio.create_task(self.perfmon.start(self._on_metrics)),
            asyncio.create_task(self.health.start()),
        ]
        
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _on_metrics(self, metrics):
        """Callback when metrics are collected."""
        await self._send(create_envelope(
            MessageType.METRICS,
            "agent",
            "orchestrator",
            metrics.dict() if hasattr(metrics, 'dict') else metrics
        ))

    async def _receive_loop(self):
        try:
            async for message in self.websocket:
                envelope = Envelope.parse_raw(message)
                await self._dispatch(envelope)
        except websockets.ConnectionClosed:
            print(f"[{self.agent_id}] Disconnected from orchestrator")
        except Exception as e:
            print(f"[{self.agent_id}] Receive error: {e}")

    async def _dispatch(self, envelope: Envelope):
        handlers = {
            MessageType.EXECUTE: self._handle_execute,
            MessageType.TUNE_REQUEST: self._handle_tune_request,
            MessageType.QUERY: self._handle_query,
            MessageType.CONFIGURE: self._handle_configure,
            MessageType.SHUTDOWN: self._handle_shutdown,
        }
        
        handler = handlers.get(envelope.msg_type)
        if handler:
            await handler(envelope)
        else:
            print(f"[{self.agent_id}] Unhandled: {envelope.msg_type}")

    async def _handle_execute(self, envelope: Envelope):
        command = envelope.payload.get("command")
        args = envelope.payload.get("args", {})
        adapter_name = envelope.payload.get("adapter", "adb")
        
        adapter = self.adapters.get(adapter_name)
        if not adapter:
            result = {"success": False, "error": f"Unknown adapter: {adapter_name}"}
        else:
            try:
                result_obj = await adapter.execute(command, args)
                result = {
                    "success": result_obj.success,
                    "data": result_obj.data,
                    "error": result_obj.error,
                    "execution_time_ms": result_obj.execution_time_ms,
                }
            except Exception as e:
                result = {"success": False, "error": str(e), "execution_time_ms": 0}

        await self._send(create_envelope(
            MessageType.RESULT,
            "agent",
            "orchestrator",
            result,
            envelope.msg_id
        ))

    async def _handle_tune_request(self, envelope: Envelope):
        try:
            result = await self.graphics.apply_tune(envelope.payload)
            await self._send(create_envelope(
                MessageType.TUNE_APPLIED,
                "agent",
                "orchestrator",
                result,
                envelope.msg_id
            ))
        except Exception as e:
            await self._send(create_envelope(
                MessageType.TUNE_APPLIED,
                "agent",
                "orchestrator",
                {"strategy": envelope.payload.get("strategy"), "applied": False, "error": str(e)},
                envelope.msg_id
            ))

    async def _handle_query(self, envelope: Envelope):
        try:
            query_payload = envelope.payload
            result = await self.research.execute(query_payload)
            await self._send(create_envelope(
                MessageType.RESEARCH_RESULT,
                "agent",
                "orchestrator",
                result,
                envelope.msg_id
            ))
        except Exception as e:
            await self._send(create_envelope(
                MessageType.RESEARCH_RESULT,
                "agent",
                "orchestrator",
                {"query": envelope.payload.get("query"), "summary": f"Error: {e}", "confidence": 0.0},
                envelope.msg_id
            ))

    async def _handle_configure(self, envelope: Envelope):
        self.config.update(envelope.payload.get("config", {}))
        await self._send(create_envelope(
            MessageType.RESULT,
            "agent",
            "orchestrator",
            {"status": "configured"},
            envelope.msg_id
        ))

    async def _handle_shutdown(self, envelope: Envelope):
        await self.shutdown()

    async def _heartbeat_loop(self):
        while self.running:
            await asyncio.sleep(10)
            if self.websocket:
                try:
                    await self._send(create_heartbeat("agent", "orchestrator", self.health.get_status()))
                except Exception:
                    pass

    async def _send(self, envelope: Envelope):
        if self.websocket:
            try:
                await self.websocket.send(envelope.json())
            except Exception as e:
                print(f"[{self.agent_id}] Send error: {e}")

    async def shutdown(self):
        self.running = False
        if self.websocket:
            await self.websocket.close()
        print(f"[{self.agent_id}] Shutdown complete")


async def main():
    config_path = Path(os.environ.get("AGENT_CONFIG", "/data/local/tmp/ai-agent/config/device.yaml"))
    agent = DeviceAgent(config_path)
    
    loop = asyncio.get_event_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(agent.shutdown()))
    
    await agent.start()


if __name__ == "__main__":
    asyncio.run(main())