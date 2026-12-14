"""
Health monitoring for the agent itself.
"""
from __future__ import annotations

import asyncio
import time
import psutil
from typing import Dict, Any
from dataclasses import dataclass, field


@dataclass
class HealthStatus:
    agent_uptime: float
    memory_mb: float
    cpu_percent: float
    disk_usage_percent: float
    connections: int
    last_metrics_sent: float
    errors_count: int
    warnings: list = field(default_factory=list)


class HealthMonitor:
    """Monitor agent process health."""

    def __init__(self, config):
        self.config = config
        self.start_time = time.time()
        self.last_metrics_sent = 0
        self.errors_count = 0
        self.warnings = []
        self._running = False
        self._task = None

    async def start(self):
        """Start health monitoring loop."""
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())

    async def stop(self):
        """Stop health monitoring."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _monitor_loop(self):
        while self._running:
            await asyncio.sleep(30)  # Check every 30 seconds
            self._check_health()

    def _check_health(self):
        try:
            process = psutil.Process()
            mem = process.memory_info()
            cpu = process.cpu_percent()

            # Check memory
            if mem.rss > 500 * 1024 * 1024:  # 500MB
                self.warnings.append(f"High memory usage: {mem.rss / 1024 / 1024:.1f}MB")

            # Check CPU
            if cpu > 80:
                self.warnings.append(f"High CPU usage: {cpu}%")

            # Trim warnings
            if len(self.warnings) > 50:
                self.warnings = self.warnings[-50:]

        except Exception as e:
            self.errors_count += 1
            self.warnings.append(f"Health check error: {e}")

    def get_status(self) -> Dict[str, Any]:
        try:
            process = psutil.Process()
            mem = process.memory_info()
            cpu = process.cpu_percent()
            disk = psutil.disk_usage("/data")

            return {
                "agent_uptime": time.time() - self.start_time,
                "memory_mb": mem.rss / 1024 / 1024,
                "cpu_percent": cpu,
                "disk_usage_percent": disk.percent,
                "connections": len(process.connections()) if hasattr(process, 'connections') else 0,
                "last_metrics_sent": self.last_metrics_sent,
                "errors_count": self.errors_count,
                "warnings": self.warnings[-10:],  # Last 10 warnings
            }
        except Exception as e:
            return {"error": str(e)}

    def record_metrics_sent(self):
        self.last_metrics_sent = time.time()

    def record_error(self):
        self.errors_count += 1