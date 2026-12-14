"""
PerfMon Engine - Collects and streams system metrics.
"""
from __future__ import annotations

import asyncio
import time
from typing import Dict, Any, Optional
from dataclasses import dataclass

from shared.protocol import MetricsPayload, CpuMetrics, GpuMetrics, MemoryMetrics, FpsMetrics, BatteryMetrics, NetworkMetrics, ThermalMetrics


@dataclass
class MonitorConfig:
    cpu_interval: float = 1.0
    gpu_interval: float = 1.0
    memory_interval: float = 2.0
    fps_interval: float = 1.0
    battery_interval: float = 5.0
    network_interval: float = 2.0
    thermal_interval: float = 2.0


class PerfMonEngine:
    """Main performance monitoring engine."""

    def __init__(self, config, adapters):
        self.config = config
        self.adapters = adapters
        self.monitor_config = MonitorConfig()
        self._running = False
        self._tasks = []
        self._latest_metrics: Optional[MetricsPayload] = None
        self._callbacks = []

    def add_callback(self, callback):
        """Add callback for metrics updates."""
        self._callbacks.append(callback)

    async def start(self):
        """Start all monitoring tasks."""
        self._running = True
        self._tasks = [
            asyncio.create_task(self._cpu_loop()),
            asyncio.create_task(self._gpu_loop()),
            asyncio.create_task(self._memory_loop()),
            asyncio.create_task(self._fps_loop()),
            asyncio.create_task(self._battery_loop()),
            asyncio.create_task(self._network_loop()),
            asyncio.create_task(self._thermal_loop()),
            asyncio.create_task(self._emit_loop()),
        ]

    async def stop(self):
        """Stop all monitoring tasks."""
        self._running = False
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)

    async def _emit_loop(self):
        """Emit combined metrics at regular intervals."""
        while self._running:
            await asyncio.sleep(1.0)  # Emit every second
            if self._latest_metrics:
                for callback in self._callbacks:
                    try:
                        await callback(self._latest_metrics)
                    except Exception as e:
                        print(f"Metrics callback error: {e}")

    # ===== Individual Monitor Loops =====

    async def _cpu_loop(self):
        while self._running:
            try:
                metrics = await self._collect_cpu()
                if self._latest_metrics:
                    self._latest_metrics.cpu = metrics
            except Exception as e:
                print(f"CPU monitor error: {e}")
            await asyncio.sleep(self.monitor_config.cpu_interval)

    async def _gpu_loop(self):
        while self._running:
            try:
                metrics = await self._collect_gpu()
                if self._latest_metrics:
                    self._latest_metrics.gpu = metrics
            except Exception as e:
                print(f"GPU monitor error: {e}")
            await asyncio.sleep(self.monitor_config.gpu_interval)

    async def _memory_loop(self):
        while self._running:
            try:
                metrics = await self._collect_memory()
                if self._latest_metrics:
                    self._latest_metrics.memory = metrics
            except Exception as e:
                print(f"Memory monitor error: {e}")
            await asyncio.sleep(self.monitor_config.memory_interval)

    async def _fps_loop(self):
        while self._running:
            try:
                metrics = await self._collect_fps()
                if self._latest_metrics:
                    self._latest_metrics.fps = metrics
            except Exception as e:
                print(f"FPS monitor error: {e}")
            await asyncio.sleep(self.monitor_config.fps_interval)

    async def _battery_loop(self):
        while self._running:
            try:
                metrics = await self._collect_battery()
                if self._latest_metrics:
                    self._latest_metrics.battery = metrics
            except Exception as e:
                print(f"Battery monitor error: {e}")
            await asyncio.sleep(self.monitor_config.battery_interval)

    async def _network_loop(self):
        while self._running:
            try:
                metrics = await self._collect_network()
                if self._latest_metrics:
                    self._latest_metrics.network = metrics
            except Exception as e:
                print(f"Network monitor error: {e}")
            await asyncio.sleep(self.monitor_config.network_interval)

    async def _thermal_loop(self):
        while self._running:
            try:
                metrics = await self._collect_thermal()
                if self._latest_metrics:
                    self._latest_metrics.thermal = metrics
            except Exception as e:
                print(f"Thermal monitor error: {e}")
            await asyncio.sleep(self.monitor_config.thermal_interval)

    # ===== Collectors =====

    async def _collect_cpu(self) -> CpuMetrics:
        adb = self.adapters["adb"]

        # Get CPU frequencies and governors
        clusters = []
        for cluster in self.config.device_config.cpu_clusters:
            cluster_id = cluster["id"]
            cores = cluster["cores"]

            # Read current freq for first core in cluster
            freq_result = await adb.execute_raw(f"cat /sys/devices/system/cpu/cpu{cores[0]}/cpufreq/scaling_cur_freq")
            governor_result = await adb.execute_raw(f"cat /sys/devices/system/cpu/cpu{cores[0]}/cpufreq/scaling_governor")

            # Read utilization from /proc/stat
            stat_result = await adb.execute_raw("cat /proc/stat")
            cpu_utils = self._parse_cpu_stat(stat_result.data or "")

            clusters.append({
                "id": cluster_id,
                "cores": cores,
                "current_freq": int(freq_result.data or 0),
                "max_freq": cluster["max_freq"],
                "governor": governor_result.data or "unknown",
                "utilization": cpu_utils.get(cluster_id, 0),
            })

        # Get temperatures
        temps = []
        for zone in self.config.device_config.thermal_zones:
            temp_result = await adb.execute_raw(f"cat {zone['path']}/temp")
            if temp_result.success:
                temps.append(int(temp_result.data or 0) // 1000)

        return CpuMetrics(
            clusters=clusters,
            total_utilization=sum(c["utilization"] for c in clusters) / len(clusters) if clusters else 0,
            governor=clusters[0]["governor"] if clusters else "unknown",
            temperatures=temps,
        )

    def _parse_cpu_stat(self, stat_output: str) -> Dict[int, float]:
        """Parse /proc/stat for per-cluster utilization."""
        # Simplified - in production, track delta over time
        utils = {}
        lines = stat_output.strip().split('\n')
        for i, line in enumerate(lines):
            if line.startswith(f"cpu{i} ") and i > 0:
                parts = line.split()
                if len(parts) >= 8:
                    total = sum(int(x) for x in parts[1:8])
                    idle = int(parts[4])
                    # This is instantaneous, need delta for real utilization
                    utils[i - 1] = 100.0 * (1 - idle / total) if total > 0 else 0
        return utils

    async def _collect_gpu(self) -> GpuMetrics:
        adb = self.adapters["adb"]
        kgsl_path = self.config.device_config.gpu.get("kgsl_path", "/sys/class/kgsl/kgsl-3d0")

        freq_result = await adb.execute_raw(f"cat {kgsl_path}/gpuclk")
        max_freq_result = await adb.execute_raw(f"cat {kgsl_path}/max_gpuclk")
        load_result = await adb.execute_raw(f"cat {kgsl_path}/gpubusy")
        temp_result = await adb.execute_raw(f"cat {kgsl_path}/thermal_pwrlevel")
        mem_result = await adb.execute_raw(f"cat {kgsl_path}/meminfo")

        return GpuMetrics(
            frequency=int(freq_result.data or 0),
            max_frequency=int(max_freq_result.data or self.config.device_config.gpu.get("max_freq", 825000000)),
            utilization=float(load_result.data or 0),
            temperature=0,  # Not directly available without root
            memory_used=0,
            memory_total=0,
        )

    async def _collect_memory(self) -> MemoryMetrics:
        adb = self.adapters["adb"]

        meminfo_result = await adb.execute_raw("cat /proc/meminfo")
        meminfo = self._parse_meminfo(meminfo_result.data or "")

        # Get per-package PSS (top 20)
        pss_result = await adb.execute_raw("dumpsys meminfo --package")
        pss_by_package = self._parse_pss(pss_result.data or "")

        return MemoryMetrics(
            total_mb=meminfo.get("MemTotal", 0) // 1024,
            available_mb=meminfo.get("MemAvailable", 0) // 1024,
            used_mb=(meminfo.get("MemTotal", 0) - meminfo.get("MemAvailable", 0)) // 1024,
            zram_used_mb=meminfo.get("ZramUsed", 0) // 1024,
            zram_total_mb=meminfo.get("ZramTotal", 0) // 1024,
            pss_by_package=pss_by_package,
        )

    def _parse_meminfo(self, output: str) -> Dict[str, int]:
        result = {}
        for line in output.split('\n'):
            if ':' in line:
                key, val = line.split(':', 1)
                key = key.strip()
                val = val.strip().split()[0]
                try:
                    result[key] = int(val)
                except ValueError:
                    pass
        return result

    def _parse_pss(self, output: str) -> Dict[str, int]:
        result = {}
        for line in output.split('\n'):
            if 'PSS:' in line and 'kB' in line:
                parts = line.split()
                if len(parts) >= 3:
                    try:
                        pkg = parts[-1]
                        pss = int(parts[-2].replace('kB', ''))
                        result[pkg] = pss
                    except (ValueError, IndexError):
                        pass
        # Return top 20
        return dict(sorted(result.items(), key=lambda x: x[1], reverse=True)[:20])

    async def _collect_fps(self) -> FpsMetrics:
        adb = self.adapters["adb"]

        # Get SurfaceFlinger latency data
        sf_result = await adb.execute_raw("dumpsys SurfaceFlinger --latency com.android.launcher3")
        frame_times = self._parse_sf_latency(sf_result.data or "")

        # Get gfxinfo for current foreground app
        gfx_result = await adb.execute_raw("dumpsys gfxinfo")
        jank = self._parse_gfxinfo(gfx_result.data or "")

        current_fps = 1000 / (sum(frame_times) / len(frame_times)) if frame_times else 60

        return FpsMetrics(
            current_fps=current_fps,
            target_fps=self.config.device_config.display.get("current", 90),
            jank_count=jank.get("jank", 0),
            severe_jank_count=jank.get("severe_jank", 0),
            frame_times_ms=frame_times[-60:],  # Last 60 frames
        )

    def _parse_sf_latency(self, output: str) -> list:
        times = []
        for line in output.split('\n'):
            if line.strip() and not line.startswith('#'):
                parts = line.split()
                if len(parts) >= 3:
                    try:
                        # Columns: intended_vsync, frame_start, frame_end
                        intended = int(parts[0])
                        start = int(parts[1])
                        end = int(parts[2])
                        frame_time = (end - start) / 1_000_000  # ns to ms
                        if 0 < frame_time < 100:
                            times.append(frame_time)
                    except (ValueError, IndexError):
                        pass
        return times

    def _parse_gfxinfo(self, output: str) -> Dict[str, int]:
        result = {"jank": 0, "severe_jank": 0}
        for line in output.split('\n'):
            if "Janky frames" in line:
                try:
                    result["jank"] = int(line.split(":")[1].strip().split()[0])
                except (ValueError, IndexError):
                    pass
            if "Severe jank" in line:
                try:
                    result["severe_jank"] = int(line.split(":")[1].strip().split()[0])
                except (ValueError, IndexError):
                    pass
        return result

    async def _collect_battery(self) -> BatteryMetrics:
        adb = self.adapters["adb"]

        battery_result = await adb.execute_raw("dumpsys batterystats")
        parsed = self._parse_batterystats(battery_result.data or "")

        return BatteryMetrics(
            level=parsed.get("level", 0),
            status=parsed.get("status", "unknown"),
            health=parsed.get("health", "unknown"),
            temperature_c=parsed.get("temperature", 0) / 10.0,
            voltage_mv=parsed.get("voltage", 0),
            current_ma=parsed.get("current", 0),
            charge_rate_ma=parsed.get("charge_rate", 0),
        )

    def _parse_batterystats(self, output: str) -> Dict[str, Any]:
        result = {}
        for line in output.split('\n'):
            line = line.strip()
            if "level:" in line:
                result["level"] = int(line.split("level:")[1].split()[0])
            elif "status:" in line:
                result["status"] = line.split("status:")[1].split()[0]
            elif "health:" in line:
                result["health"] = line.split("health:")[1].split()[0]
            elif "temperature:" in line:
                result["temperature"] = int(line.split("temperature:")[1].split()[0])
            elif "voltage:" in line:
                result["voltage"] = int(line.split("voltage:")[1].split()[0])
            elif "current:" in line:
                result["current"] = int(line.split("current:")[1].split()[0])
        return result

    async def _collect_network(self) -> NetworkMetrics:
        adb = self.adapters["adb"]

        dev_result = await adb.execute_raw("cat /proc/net/dev")
        interfaces = self._parse_net_dev(dev_result.data or "")

        # Simple ping test
        ping_result = await adb.execute_raw("ping -c 1 -W 1 8.8.8.8 2>/dev/null | grep time= | sed 's/.*time=//' | sed 's/ ms//'")
        latency = None
        if ping_result.success and ping_result.data:
            try:
                latency = float(ping_result.data.strip())
            except ValueError:
                pass

        return NetworkMetrics(
            interfaces=interfaces,
            latency_ms=latency,
            throughput_mbps=None,  # Would need sustained measurement
        )

    def _parse_net_dev(self, output: str) -> Dict[str, Dict[str, int]]:
        result = {}
        lines = output.strip().split('\n')[2:]  # Skip header lines
        for line in lines:
            parts = line.split()
            if len(parts) >= 10:
                iface = parts[0].rstrip(':')
                result[iface] = {
                    "rx_bytes": int(parts[1]),
                    "rx_packets": int(parts[2]),
                    "tx_bytes": int(parts[9]),
                    "tx_packets": int(parts[10]),
                }
        return result

    async def _collect_thermal(self) -> ThermalMetrics:
        adb = self.adapters["adb"]

        zones = {}
        throttling = False

        for zone in self.config.device_config.thermal_zones:
            temp_result = await adb.execute_raw(f"cat {zone['path']}/temp")
            trip_result = await adb.execute_raw(f"cat {zone['path']}/trip_point_0_temp 2>/dev/null || echo 0")

            temp = int(temp_result.data or 0) // 1000
            trip = int(trip_result.data or 0) // 1000

            zones[zone["name"]] = temp
            if temp >= trip:
                throttling = True

        return ThermalMetrics(zones=zones, throttling=throttling)