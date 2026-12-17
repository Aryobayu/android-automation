"""
Orchestrator - Host-side coordinator for the mobile AI agent.
"""
from __future__ import annotations

import asyncio
import signal
import uuid
import time
from pathlib import Path
from typing import Dict, Optional, Any
from dataclasses import dataclass, field

import websockets
import yaml

from shared.protocol import (
    Envelope, MessageType, MetricsPayload, TuneRequestPayload,
    create_envelope, create_metrics
)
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
    agent_id: str


class Orchestrator:
    """Main orchestrator service."""

    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.config = self._load_config(config_path)
        self.agents: Dict[str, AgentConnection] = {}
        self.planner = Planner(self.config)
        self.scheduler = Scheduler(self.config)
        self.state = StateManager(self.config)
        self.security = SecurityGateway(self.config)
        self.running = False
        self._server = None

    def _load_config(self, path: Path) -> dict:
        if path.exists():
            with open(path) as f:
                return yaml.safe_load(f)
        return {}

    async def start(self, host: str = "0.0.0.0", port: int = 8765):
        self.running = True
        self._server = await websockets.serve(self._handle_connection, host, port)
        print(f"Orchestrator listening on ws://{host}:{port}")

        # Setup signal handlers
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.shutdown()))

        await self._server.wait_closed()

    async def shutdown(self):
        print("Shutting down orchestrator...")
        self.running = False
        if self._server:
            self._server.close()
            await self._server.wait_closed()

        # Close all agent connections
        for agent in self.agents.values():
            await agent.websocket.close()

    async def _handle_connection(self, ws: websockets.WebSocketServerProtocol):
        agent_id = str(uuid.uuid4())[:8]
        print(f"Agent connected: {agent_id}")

        try:
            async for message in ws:
                try:
                    envelope = Envelope.from_json(message)
                    await self._route_message(agent_id, envelope, ws)
                except Exception as e:
                    print(f"Message parse error: {e}")
        except websockets.ConnectionClosed:
            pass
        finally:
            self.agents.pop(agent_id, None)
            print(f"Agent disconnected: {agent_id}")

    async def _route_message(self, agent_id: str, envelope: Envelope, ws: websockets.WebSocketServerProtocol):
        # Security check
        if not self.security.check(envelope):
            await self._send(ws, create_envelope(
                MessageType.RESULT,
                "orchestrator",
                agent_id,
                {"error": "Command rejected by security policy"},
                envelope.msg_id
            ))
            return

        handlers = {
            MessageType.REGISTER: self._handle_register,
            MessageType.HEARTBEAT: self._handle_heartbeat,
            MessageType.METRICS: self._handle_metrics,
            MessageType.ALERT: self._handle_alert,
            MessageType.RESULT: self._handle_result,
            MessageType.RESEARCH_RESULT: self._handle_research_result,
            MessageType.TUNE_REQUEST: self._handle_tune_request,
            MessageType.TUNE_APPLIED: self._handle_tune_applied,
            MessageType.QUERY: self._handle_query,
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
            last_heartbeat=time.time(),
            agent_id=agent_id,
        )
        print(f"Registered agent {agent_id}: {envelope.payload.get('device_info', {}).get('model', 'Unknown')}")

        # Send initial config
        await self._send(ws, create_envelope(
            MessageType.CONFIGURE,
            "orchestrator",
            agent_id,
            {"config": self.config}
        ))

    async def _handle_heartbeat(self, agent_id: str, envelope: Envelope, ws):
        if agent_id in self.agents:
            self.agents[agent_id].last_heartbeat = time.time()

    async def _handle_metrics(self, agent_id: str, envelope: Envelope, ws):
        try:
            metrics = MetricsPayload(**envelope.payload)
            self.state.record_metrics(agent_id, metrics)

            # Scheduler evaluates and may issue tune requests
            actions = self.scheduler.evaluate(metrics)
            for action in actions:
                await self._send(ws, create_envelope(
                    MessageType.TUNE_REQUEST,
                    "orchestrator",
                    agent_id,
                    action.to_dict() if hasattr(action, 'to_dict') else action
                ))
        except Exception as e:
            print(f"Metrics handling error: {e}")

    async def _handle_alert(self, agent_id: str, envelope: Envelope, ws):
        print(f"ALERT from {agent_id}: {envelope.payload}")
        self.state.record_alert(agent_id, envelope.payload)

    async def _handle_result(self, agent_id: str, envelope: Envelope, ws):
        corr_id = envelope.correlation_id
        if corr_id:
            self.state.resolve_pending(corr_id, envelope.payload)

    async def _handle_research_result(self, agent_id: str, envelope: Envelope, ws):
        print(f"Research result from {agent_id}: {envelope.payload.get('summary', '')[:100]}")
        self.state.record_research(agent_id, envelope.payload)

    async def _handle_query(self, agent_id: str, envelope: Envelope, ws):
        print(f"Query from {agent_id}: {envelope.payload.get('query', '')[:100]}")
        self.state.record_research(agent_id, envelope.payload)
        # Kirim acknowledgment balik
        await self._send(ws, create_envelope(
            MessageType.RESULT,
            "orchestrator",
            agent_id,
            {"status": "query_received", "query": envelope.payload.get("query")},
            envelope.msg_id
        ))

    async def _handle_tune_applied(self, agent_id: str, envelope: Envelope, ws):
        print(f"Tune applied on {agent_id}: {envelope.payload.get('strategy')} - {envelope.payload.get('changes')}")
        self.state.record_tune(agent_id, envelope.payload)

    async def _handle_tune_request(self, agent_id: str, envelope: Envelope, ws):
        print(f"Tune request from {agent_id}: {envelope.payload.get('strategy')} - {envelope.payload.get('parameters')}")
        # Kirim acknowledgment balik
        await self._send(ws, create_envelope(
            MessageType.RESULT,
            "orchestrator",
            agent_id,
            {"status": "tune_received", "strategy": envelope.payload.get("strategy")},
            envelope.msg_id
        ))

    async def _send(self, ws, envelope: Envelope):
        try:
            await ws.send(envelope.to_json())
        except Exception as e:
            print(f"Send error: {e}")

    # ===== Public API for external control =====

    async def execute_command(self, agent_id: str, command: str, args: dict, adapter: str = "adb") -> dict:
        """Execute command on agent."""
        if agent_id not in self.agents:
            return {"error": "Agent not connected"}

        ws = self.agents[agent_id].websocket
        corr_id = str(uuid.uuid4())

        await self._send(ws, create_envelope(
            MessageType.EXECUTE,
            "orchestrator",
            agent_id,
            {"command": command, "args": args, "adapter": adapter},
            corr_id
        ))

        # Wait for result
        return await self.state.wait_for_result(corr_id, timeout=30)

    async def query_research(self, agent_id: str, query: str, mode: str = "auto") -> dict:
        """Send research query to agent."""
        if agent_id not in self.agents:
            return {"error": "Agent not connected"}

        ws = self.agents[agent_id].websocket
        corr_id = str(uuid.uuid4())

        await self._send(ws, create_envelope(
            MessageType.QUERY,
            "orchestrator",
            agent_id,
            {"query": query, "mode": mode, "max_sources": 5},
            corr_id
        ))

        return await self.state.wait_for_result(corr_id, timeout=60)

    async def request_tune(self, agent_id: str, strategy: str, **params) -> dict:
        """Request graphics tuning."""
        if agent_id not in self.agents:
            return {"error": "Agent not connected"}

        ws = self.agents[agent_id].websocket
        corr_id = str(uuid.uuid4())

        await self._send(ws, create_envelope(
            MessageType.TUNE_REQUEST,
            "orchestrator",
            agent_id,
            {"strategy": strategy, "parameters": params, "priority": 5},
            corr_id
        ))

        return await self.state.wait_for_result(corr_id, timeout=10)

    def get_agent_status(self, agent_id: str) -> dict:
        """Get agent connection status."""
        if agent_id not in self.agents:
            return {"connected": False}

        agent = self.agents[agent_id]
        return {
            "connected": True,
            "agent_id": agent_id,
            "device_info": agent.device_info,
            "capabilities": agent.capabilities,
            "last_heartbeat": agent.last_heartbeat,
            "uptime": time.time() - agent.last_heartbeat,
        }

    def list_agents(self) -> list:
        """List all connected agents."""
        return [self.get_agent_status(aid) for aid in self.agents]


async def main():
    config_path = Path("config/orchestrator.yaml")
    orchestrator = Orchestrator(config_path)
    await orchestrator.start()


if __name__ == "__main__":
    asyncio.run(main())