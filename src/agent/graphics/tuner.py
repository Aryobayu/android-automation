"""
Graphics Tuner - Adaptive GPU/CPU tuning for performance and quality.
"""
from __future__ import annotations

import asyncio
from typing import Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum

from shared.protocol import TuneRequestPayload, TuneAppliedPayload


class TuneStrategy(str, Enum):
    GAME_MODE = "game_mode"
    THERMAL_THROTTLE = "thermal_throttle"
    BATTERY_SAVER = "battery_saver"
    QUALITY_BOOST = "quality_boost"
    CUSTOM = "custom"


@dataclass
class TuningProfile:
    name: str
    refresh_rate: Optional[int] = None
    min_refresh_rate: Optional[int] = None
    game_mode: Optional[str] = None  # standard, performance, battery
    resolution_scale: float = 1.0
    fps_limit: Optional[int] = None
    gpu_freq_max: Optional[int] = None
    cpu_governor: Optional[str] = None
    thermal_limit: Optional[int] = None


# Predefined profiles
PROFILES = {
    TuneStrategy.GAME_MODE: TuningProfile(
        name="Game Mode",
        game_mode="performance",
        refresh_rate=90,
        min_refresh_rate=60,
        fps_limit=60,
    ),
    TuneStrategy.THERMAL_THROTTLE: TuningProfile(
        name="Thermal Throttle",
        game_mode="battery",
        refresh_rate=60,
        min_refresh_rate=30,
        fps_limit=30,
        resolution_scale=0.75,
    ),
    TuneStrategy.BATTERY_SAVER: TuningProfile(
        name="Battery Saver",
        game_mode="battery",
        refresh_rate=60,
        min_refresh_rate=30,
        fps_limit=30,
        resolution_scale=0.8,
    ),
    TuneStrategy.QUALITY_BOOST: TuningProfile(
        name="Quality Boost",
        game_mode="performance",
        refresh_rate=90,
        min_refresh_rate=90,
        fps_limit=90,
        resolution_scale=1.0,
    ),
}


class GraphicsTuner:
    """Adaptive graphics tuning engine."""

    def __init__(self, config, adapters):
        self.config = config
        self.adapters = adapters
        self.current_profile: Optional[TuningProfile] = None
        self.package_profiles: Dict[str, TuningProfile] = {}
        self._last_thermal_state = "normal"

    async def apply_tune(self, request: TuneRequestPayload) -> Dict[str, Any]:
        """Apply a tuning request."""
        strategy = request.strategy
        target_package = request.target_package
        parameters = request.parameters

        # Get base profile
        if strategy in PROFILES:
            profile = PROFILES[strategy]
        else:
            profile = TuningProfile(name="Custom", **parameters)

        # Override with request parameters
        for key, value in parameters.items():
            if hasattr(profile, key):
                setattr(profile, key, value)

        # Apply profile
        changes = await self._apply_profile(profile, target_package)
        previous = self._get_current_state()

        # Update current profile
        if target_package:
            self.package_profiles[target_package] = profile
        else:
            self.current_profile = profile

        return {
            "strategy": strategy,
            "applied": True,
            "changes": changes,
            "previous_state": previous,
            "profile": profile.name,
        }

    async def _apply_profile(self, profile: TuningProfile, target_package: Optional[str]) -> Dict[str, Any]:
        """Apply tuning profile via available no-root levers."""
        changes = {}
        adb = self.adapters["adb"]

        # 1. Game mode (per-package or global)
        if profile.game_mode:
            if target_package:
                result = await adb.execute("cmd", {
                    "service": "game",
                    "action": f"mode {target_package} {profile.game_mode}"
                })
            else:
                result = await adb.execute("cmd", {
                    "service": "game",
                    "action": f"mode default {profile.game_mode}"
                })
            changes["game_mode"] = {"target": target_package or "global", "mode": profile.game_mode, "success": result.success}

        # 2. Refresh rate
        if profile.refresh_rate:
            result = await adb.execute("settings_put", {
                "namespace": "global",
                "key": "peak_refresh_rate",
                "value": str(profile.refresh_rate)
            })
            changes["peak_refresh_rate"] = {"value": profile.refresh_rate, "success": result.success}

        if profile.min_refresh_rate:
            result = await adb.execute("settings_put", {
                "namespace": "global",
                "key": "min_refresh_rate",
                "value": str(profile.min_refresh_rate)
            })
            changes["min_refresh_rate"] = {"value": profile.min_refresh_rate, "success": result.success}

        # 3. FPS limit (via game driver or app ops)
        if profile.fps_limit and target_package:
            # Try game driver FPS override
            result = await adb.execute("cmd", {
                "service": "game",
                "action": f"set-fps {target_package} {profile.fps_limit}"
            })
            changes["fps_limit"] = {"package": target_package, "limit": profile.fps_limit, "success": result.success}

        # 4. Resolution scale (limited without root)
        if profile.resolution_scale < 1.0 and target_package:
            # Can only suggest via game mode or app-specific settings
            changes["resolution_scale"] = {"package": target_package, "scale": profile.resolution_scale, "note": "Requires app support"}

        # 5. GPU freq (not available without root)
        if profile.gpu_freq_max:
            changes["gpu_freq_max"] = {"value": profile.gpu_freq_max, "note": "Requires root"}

        # 6. CPU governor (not available without root)
        if profile.cpu_governor:
            changes["cpu_governor"] = {"value": profile.cpu_governor, "note": "Requires root"}

        # 7. Thermal limit override (limited)
        if profile.thermal_limit:
            result = await adb.execute("cmd", {
                "service": "thermalservice",
                "action": f"override-status {profile.thermal_limit}"
            })
            changes["thermal_override"] = {"level": profile.thermal_limit, "success": result.success}

        return changes

    def _get_current_state(self) -> Dict[str, Any]:
        """Get current tuning state."""
        return {
            "current_profile": self.current_profile.name if self.current_profile else None,
            "package_profiles": {k: v.name for k, v in self.package_profiles.items()},
        }

    async def evaluate_thermal(self, thermal_metrics) -> Optional[TuneRequestPayload]:
        """Evaluate thermal state and return tune request if needed."""
        max_temp = max(thermal_metrics.zones.values()) if thermal_metrics.zones else 0
        thresholds = self.config.thresholds.thermal

        new_state = "normal"
        if max_temp >= thresholds.get("critical_c", 55):
            new_state = "critical"
        elif max_temp >= thresholds.get("throttle_c", 48):
            new_state = "throttle"
        elif max_temp >= thresholds.get("warning_c", 42):
            new_state = "warning"

        if new_state != self._last_thermal_state:
            self._last_thermal_state = new_state

            if new_state in ("throttle", "critical"):
                return TuneRequestPayload(
                    strategy=TuneStrategy.THERMAL_THROTTLE,
                    priority=10,
                    parameters={"thermal_limit": 2 if new_state == "critical" else 1}
                )
            elif new_state == "warning":
                return TuneRequestPayload(
                    strategy=TuneStrategy.THERMAL_THROTTLE,
                    priority=5,
                    parameters={"thermal_limit": 1}
                )
            elif new_state == "normal" and self._last_thermal_state in ("throttle", "critical"):
                # Recover - restore previous profile
                return TuneRequestPayload(
                    strategy=TuneStrategy.QUALITY_BOOST,
                    priority=1,
                )

        return None

    async def evaluate_battery(self, battery_metrics) -> Optional[TuneRequestPayload]:
        """Evaluate battery state."""
        thresholds = self.config.thresholds.battery

        if battery_metrics.level <= thresholds.get("critical_percent", 10):
            return TuneRequestPayload(
                strategy=TuneStrategy.BATTERY_SAVER,
                priority=10,
            )
        elif battery_metrics.level <= thresholds.get("low_percent", 20):
            return TuneRequestPayload(
                strategy=TuneStrategy.BATTERY_SAVER,
                priority=5,
            )

        # If charging and cool, can boost
        if battery_metrics.status == "charging" and battery_metrics.temperature_c < thresholds.get("temp_max_c", 40):
            return TuneRequestPayload(
                strategy=TuneStrategy.QUALITY_BOOST,
                priority=1,
            )

        return None

    async def evaluate_fps(self, fps_metrics) -> Optional[TuneRequestPayload]:
        """Evaluate FPS and suggest adjustments."""
        thresholds = self.config.thresholds.fps

        if fps_metrics.current_fps < thresholds.get("min_acceptable", 30):
            # Severe performance issue
            return TuneRequestPayload(
                strategy=TuneStrategy.THERMAL_THROTTLE,
                priority=8,
                parameters={"fps_limit": 30, "refresh_rate": 60}
            )
        elif fps_metrics.current_fps < thresholds.get("target", 60) and fps_metrics.jank_count > 10:
            # Moderate issue
            return TuneRequestPayload(
                strategy=TuneStrategy.GAME_MODE,
                priority=3,
                parameters={"game_mode": "performance"}
            )

        return None