"""
Agent runtime - manages lifecycle, config, and component registry.
"""
from __future__ import annotations

import yaml
from pathlib import Path
from typing import Any, Dict, Optional
from dataclasses import dataclass, field


@dataclass
class DeviceConfig:
    serial: str
    model: str
    codename: str
    brand: str
    android_version: int
    api_level: int
    arch: str
    cpu_clusters: list = field(default_factory=list)
    gpu: dict = field(default_factory=dict)
    thermal_zones: list = field(default_factory=list)
    display: dict = field(default_factory=dict)
    battery: dict = field(default_factory=dict)
    termux: dict = field(default_factory=dict)
    chrome: dict = field(default_factory=dict)
    capabilities: dict = field(default_factory=dict)

    def dict(self) -> Dict[str, Any]:
        return {
            "serial": self.serial,
            "model": self.model,
            "codename": self.codename,
            "brand": self.brand,
            "android_version": self.android_version,
            "api_level": self.api_level,
            "arch": self.arch,
            "cpu_clusters": self.cpu_clusters,
            "gpu": self.gpu,
            "thermal_zones": self.thermal_zones,
            "display": self.display,
            "battery": self.battery,
            "termux": self.termux,
            "chrome": self.chrome,
            "capabilities": self.capabilities,
        }


@dataclass
class ThresholdsConfig:
    thermal: dict = field(default_factory=dict)
    fps: dict = field(default_factory=dict)
    battery: dict = field(default_factory=dict)
    memory: dict = field(default_factory=dict)
    cpu: dict = field(default_factory=dict)
    network: dict = field(default_factory=dict)


class AgentRuntime:
    """Main runtime container for the device agent."""

    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.device_config: Optional[DeviceConfig] = None
        self.thresholds: Optional[ThresholdsConfig] = None
        self._load_config()

    def _load_config(self):
        with open(self.config_path) as f:
            data = yaml.safe_load(f)

        device_data = data.get("device", {})
        self.device_config = DeviceConfig(**device_data)

        thresholds_path = self.config_path.parent / "thresholds.yaml"
        if thresholds_path.exists():
            with open(thresholds_path) as f:
                t_data = yaml.safe_load(f)
            self.thresholds = ThresholdsConfig(**t_data)
        else:
            self.thresholds = ThresholdsConfig()

    def update(self, updates: Dict[str, Any]):
        """Update runtime config with new values."""
        if "thresholds" in updates:
            for key, value in updates["thresholds"].items():
                if hasattr(self.thresholds, key):
                    getattr(self.thresholds, key).update(value)

    def get_adapter_config(self, adapter: str) -> Dict[str, Any]:
        """Get configuration for a specific adapter."""
        base = {
            "serial": self.device_config.serial,
        }

        if adapter == "termux":
            base.update({
                "termux_prefix": self.device_config.termux.get("prefix"),
                "timeout": 60,
            })
        elif adapter == "chrome":
            base.update({
                "host": "localhost",
                "port": self.device_config.chrome.get("remote_debug_port", 9222),
            })
        elif adapter == "adb":
            base.update({"timeout": 30})

        return base