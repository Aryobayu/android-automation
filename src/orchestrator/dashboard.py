"""
Dashboard - Real-time terminal UI for monitoring agents.
"""
from __future__ import annotations

import asyncio
from typing import Dict, Any, Optional
from dataclasses import dataclass

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Static, DataTable, Log, Sparkline
from textual.reactive import reactive


@dataclass
class AgentMetrics:
    agent_id: str
    device_info: Dict[str, Any]
    cpu: Dict[str, Any]
    gpu: Dict[str, Any]
    memory: Dict[str, Any]
    fps: Dict[str, Any]
    battery: Dict[str, Any]
    thermal: Dict[str, Any]
    last_update: float


class MetricsPanel(Static):
    """Panel showing metrics for one agent."""

    agent_id: reactive[str] = reactive("")
    metrics: reactive[Optional[AgentMetrics]] = reactive(None)

    def watch_metrics(self, metrics: Optional[AgentMetrics]):
        self.refresh()

    def render(self):
        if not self.metrics:
            return f"[dim]Agent {self.agent_id}: Waiting for data...[/dim]"

        m = self.metrics
        return f"""
[bold cyan]Agent: {m.agent_id}[/bold cyan] [dim]({m.device_info.get('model', 'Unknown')})[/dim]
[bold]CPU:[/bold] {m.cpu.get('total_utilization', 0):.1f}% | Gov: {m.cpu.get('governor', 'N/A')} | Temp: {m.cpu.get('temperatures', [0])[0]}°C
[bold]GPU:[/bold] {m.gpu.get('utilization', 0):.1f}% | Freq: {m.gpu.get('frequency', 0)//1_000_000}MHz | Max: {m.gpu.get('max_frequency', 0)//1_000_000}MHz
[bold]RAM:[/bold] {m.memory.get('used_mb', 0)} / {m.memory.get('total_mb', 0)} MB | Avail: {m.memory.get('available_mb', 0)} MB
[bold]FPS:[/bold] {m.fps.get('current_fps', 0):.1f} / {m.fps.get('target_fps', 60)} | Jank: {m.fps.get('jank_count', 0)} | Severe: {m.fps.get('severe_jank_count', 0)}
[bold]Battery:[/bold] {m.battery.get('level', 0)}% | {m.battery.get('status', 'N/A')} | {m.battery.get('temperature_c', 0):.1f}°C | {m.battery.get('current_ma', 0)}mA
[bold]Thermal:[/bold] {', '.join(f'{k}: {v}°C' for k, v in m.thermal.get('zones', {}).items())} | Throttling: {'YES' if m.thermal.get('throttling') else 'NO'}
"""


class DashboardApp(App):
    """Real-time monitoring dashboard."""

    CSS = """
    Screen {
        layout: vertical;
    }
    Header {
        background: $primary;
        color: $text;
    }
    Footer {
        background: $primary;
        color: $text;
    }
    #agents-container {
        layout: vertical;
        height: 1fr;
    }
    .agent-panel {
        border: solid $primary;
        margin: 1;
        padding: 1;
        height: auto;
        min-height: 20;
    }
    #log-panel {
        height: 20;
        border: solid $secondary;
        margin: 1;
    }
    DataTable {
        height: 15;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("r", "refresh", "Refresh"),
        ("c", "clear_log", "Clear Log"),
    ]

    def __init__(self, orchestrator):
        super().__init__()
        self.orchestrator = orchestrator
        self.agent_panels: Dict[str, MetricsPanel] = {}
        self.log_widget: Optional[Log] = None

    def compose(self) -> ComposeResult:
        yield Header(name="AI Agent Orchestrator Dashboard")
        with Container(id="agents-container"):
            # Panels will be added dynamically
            pass
        yield Log(id="log-panel", highlight=True)
        yield Footer()

    async def on_mount(self):
        self.log_widget = self.query_one("#log-panel", Log)
        self.log_widget.write_line("[green]Dashboard started[/green]")
        self.set_interval(1.0, self.update_panels)

    def update_panels(self):
        """Update agent panels with latest metrics."""
        container = self.query_one("#agents-container")

        for agent_id, agent in self.orchestrator.agents.items():
            if agent_id not in self.agent_panels:
                panel = MetricsPanel(classes="agent-panel", id=f"panel-{agent_id}")
                self.agent_panels[agent_id] = panel
                container.mount(panel)

            # Get latest metrics from state
            state = self.orchestrator.state
            metrics = state.get_latest_metrics(agent_id)

            if metrics:
                self.agent_panels[agent_id].metrics = AgentMetrics(
                    agent_id=agent_id,
                    device_info=agent.device_info,
                    cpu={"total_utilization": metrics.cpu.total_utilization, "governor": metrics.cpu.governor, "temperatures": metrics.cpu.temperatures},
                    gpu={"utilization": metrics.gpu.utilization, "frequency": metrics.gpu.frequency, "max_frequency": metrics.gpu.max_frequency},
                    memory={"used_mb": metrics.memory.used_mb, "total_mb": metrics.memory.total_mb, "available_mb": metrics.memory.available_mb},
                    fps={"current_fps": metrics.fps.current_fps, "target_fps": metrics.fps.target_fps, "jank_count": metrics.fps.jank_count, "severe_jank_count": metrics.fps.severe_jank_count},
                    battery={"level": metrics.battery.level, "status": metrics.battery.status, "temperature_c": metrics.battery.temperature_c, "current_ma": metrics.battery.current_ma},
                    thermal={"zones": metrics.thermal.zones, "throttling": metrics.thermal.throttling},
                    last_update=metrics.timestamp,
                )

    def log(self, message: str):
        if self.log_widget:
            self.log_widget.write_line(message)

    def action_clear_log(self):
        if self.log_widget:
            self.log_widget.clear()

    async def action_refresh(self):
        self.update_panels()
        self.log("[yellow]Refreshed[/yellow]")


async def run_dashboard(orchestrator):
    """Run the dashboard app."""
    app = DashboardApp(orchestrator)
    await app.run_async()