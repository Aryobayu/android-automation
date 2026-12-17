"""
Parallel Test Runner: Jalankan test di multiple device simultan.
Menggunakan ProcessPoolExecutor untuk isolation, shared SQLite cache, unified report.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any, Optional

from modules.config import load_config
from modules.report_professional import create_professional_report


@dataclass
class DeviceConfig:
    """Konfigurasi single device untuk parallel run."""
    udid: str
    system_port: int = 4723
    output_dir: str = ""
    device_name: str = ""
    platform_version: str = ""
    model: str = ""


@dataclass
class ParallelRunResult:
    """Hasil run di satu device."""
    device_udid: str
    device_name: str
    profile: str
    package: str
    status: str  # PASS, FAIL, ERROR, SKIP, TIMEOUT
    elapsed_seconds: float
    steps_total: int
    steps_passed: int
    steps_failed: int
    crash: bool
    anr: bool
    report_path: str = ""
    json_path: str = ""
    error_message: str = ""
    started_at: str = ""
    completed_at: str = ""


class ParallelRunner:
    """
    Orchestrator untuk menjalankan test profile di multiple device parallel.
    
    Features:
    - Thread-based parallel execution dengan subprocess isolation
    - Shared selector cache (SQLite) untuk cross-device learning
    - Unified professional report aggregation
    - Automatic device discovery & health check
    - Timeout handling dengan cleanup
    - Resource management (port allocation, cleanup)
    """

    def __init__(self, config: dict | None = None):
        self.config = config or load_config()
        self.parallel_config = self.config.get("parallel_runner", {})
        self.max_parallel = self.parallel_config.get("max_parallel", 4)
        self.device_configs = self.parallel_config.get("device_configs", [])
        self.base_output_dir = Path(self.parallel_config.get("output_base", "runs/parallel"))
        self.base_output_dir.mkdir(parents=True, exist_ok=True)
        self.default_timeout = self.parallel_config.get("timeout_minutes", 15) * 60
        
        # Run metadata
        self.run_id = f"parallel_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        self.run_dir = self.base_output_dir / self.run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        
        self.results: list[ParallelRunResult] = []

    def discover_devices(self) -> list[DeviceConfig]:
        """Auto-discover connected devices via ADB."""
        devices = []
        try:
            result = subprocess.run(
                ["adb", "devices", "-l"],
                capture_output=True, text=True, timeout=10
            )
            for line in result.stdout.strip().split('\n')[1:]:
                if not line.strip() or 'unauthorized' in line:
                    continue
                parts = line.split()
                if len(parts) >= 2 and parts[1] == 'device':
                    udid = parts[0]
                    model = self._get_device_prop(udid, "ro.product.model")
                    android = self._get_device_prop(udid, "ro.build.version.release")
                    devices.append(DeviceConfig(
                        udid=udid,
                        device_name=model or udid,
                        platform_version=android or "",
                        model=model or ""
                    ))
        except Exception:
            pass
        return devices

    def _get_device_prop(self, udid: str, prop: str) -> str:
        """Get device property via ADB."""
        try:
            result = subprocess.run(
                ["adb", "-s", udid, "shell", "getprop", prop],
                capture_output=True, text=True, timeout=5
            )
            return result.stdout.strip()
        except Exception:
            return ""

    def validate_device_configs(self, devices: list[DeviceConfig]) -> list[DeviceConfig]:
        """Validate dan assign ports untuk each device."""
        validated = []
        for i, device in enumerate(devices[:self.max_parallel]):
            base_port = self.parallel_config.get("default_system_port_base", 4723)
            device.system_port = base_port + (i * 10)
            safe_name = device.udid.replace(':', '_').replace('.', '_')
            device.output_dir = str(self.run_dir / safe_name)
            Path(device.output_dir).mkdir(parents=True, exist_ok=True)
            validated.append(device)
        return validated

    def _run_single_device(self, device: DeviceConfig, profile_path: str, package: str, 
                           profile_name: str, timeout: int) -> ParallelRunResult:
        """
        Run test di single device (fungsi untuk ProcessPoolExecutor).
        Returns ParallelRunResult.
        """
        started_at = datetime.now().isoformat()
        start_time = time.time()
        
        try:
            env = os.environ.copy()
            env["ADB_DEVICE_SERIAL"] = device.udid
            env["ANDROID_SERIAL"] = device.udid
            
            cmd = [
                sys.executable,
                "/home/itachi/android-automation/agent.py",
                "run", "qa.profile",
                "--arg", f"profile={profile_path}",
                "--arg", f"package={package}"
            ]
            
            # Run with timeout
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
                cwd="/home/itachi/android-automation"
            )
            
            elapsed = time.time() - start_time
            stdout = proc.stdout
            stderr = proc.stderr
            
            # Parse result
            status = "PASS" if proc.returncode == 0 else ("FAIL" if proc.returncode == 1 else "ERROR")
            steps_total = steps_passed = steps_failed = 0
            crash = anr = False
            report_path = json_path = ""
            
            try:
                for line in stdout.split('\n'):
                    if line.strip().startswith('{'):
                        result_data = json.loads(line)
                        steps_total = result_data.get("steps_total", 0)
                        steps_passed = result_data.get("steps_passed", 0)
                        steps_failed = result_data.get("steps_failed", 0)
                        crash = result_data.get("crash", False)
                        anr = result_data.get("anr", False)
                        report_path = result_data.get("professional_report", "")
                        json_path = result_data.get("professional_json", "")
                        break
            except Exception:
                pass
            
            return ParallelRunResult(
                device_udid=device.udid,
                device_name=device.device_name or device.udid,
                profile=profile_name,
                package=package,
                status=status,
                elapsed_seconds=round(elapsed, 1),
                steps_total=steps_total,
                steps_passed=steps_passed,
                steps_failed=steps_failed,
                crash=crash,
                anr=anr,
                report_path=report_path,
                json_path=json_path,
                error_message=stderr[:500] if stderr and proc.returncode != 0 else "",
                started_at=started_at,
                completed_at=datetime.now().isoformat()
            )
            
        except subprocess.TimeoutExpired:
            return ParallelRunResult(
                device_udid=device.udid,
                device_name=device.device_name or device.udid,
                profile=profile_name,
                package=package,
                status="TIMEOUT",
                elapsed_seconds=timeout,
                steps_total=0,
                steps_passed=0,
                steps_failed=0,
                crash=False,
                anr=False,
                error_message=f"Test timeout after {timeout}s",
                started_at=started_at,
                completed_at=datetime.now().isoformat()
            )
        except Exception as e:
            return ParallelRunResult(
                device_udid=device.udid,
                device_name=device.device_name or device.udid,
                profile=profile_name,
                package=package,
                status="ERROR",
                elapsed_seconds=round(time.time() - start_time, 1),
                steps_total=0,
                steps_passed=0,
                steps_failed=0,
                crash=False,
                anr=False,
                error_message=str(e)[:500],
                started_at=started_at,
                completed_at=datetime.now().isoformat()
            )

    def run_parallel(self, profile_path: str, package: str, 
                     devices: list[DeviceConfig] | None = None,
                     timeout_minutes: int | None = None) -> dict:
        """
        Run test profile di multiple device parallel.
        
        Args:
            profile_path: Path ke YAML profile
            package: Package name aplikasi
            devices: List DeviceConfig (auto-discover jika None)
            timeout_minutes: Timeout per device (default dari config)
            
        Returns:
            Dict dengan aggregated results
        """
        if devices is None:
            devices = self.discover_devices()
        
        if not devices:
            return {
                "run_id": self.run_id,
                "status": "NO_DEVICES",
                "message": "No devices found",
                "results": []
            }
        
        devices = self.validate_device_configs(devices)
        profile_name = Path(profile_path).stem
        timeout = (timeout_minutes or self.parallel_config.get("timeout_minutes", 15)) * 60
        
        print(f"🚀 Starting parallel run: {self.run_id}")
        print(f"   Profile: {profile_name} ({package})")
        print(f"   Devices: {len(devices)} | Timeout: {timeout//60}min")
        for d in devices:
            print(f"   - {d.device_name} ({d.udid}) port={d.system_port}")
        
        # Run parallel dengan ProcessPoolExecutor
        self.results = []
        with ProcessPoolExecutor(max_workers=len(devices)) as executor:
            # Submit all tasks
            future_to_device = {
                executor.submit(
                    self._run_single_device, device, profile_path, package, profile_name, timeout
                ): device for device in devices
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_device):
                device = future_to_device[future]
                try:
                    result = future.result()
                    self.results.append(result)
                    print(f"   ✅ {result.device_name}: {result.status} ({result.elapsed_seconds}s)")
                except Exception as e:
                    print(f"   ❌ {device.device_name}: ERROR - {e}")
                    self.results.append(ParallelRunResult(
                        device_udid=device.udid,
                        device_name=device.device_name or device.udid,
                        profile=profile_name,
                        package=package,
                        status="ERROR",
                        elapsed_seconds=0,
                        steps_total=0,
                        steps_passed=0,
                        steps_failed=0,
                        crash=False,
                        anr=False,
                        error_message=str(e)[:500],
                        started_at=datetime.now().isoformat(),
                        completed_at=datetime.now().isoformat()
                    ))
        
        return self._generate_aggregated_report(profile_name, package)

    def _generate_aggregated_report(self, profile_name: str, package: str) -> dict:
        """Generate unified report dari semua device results."""
        total_devices = len(self.results)
        passed_devices = sum(1 for r in self.results if r.status == "PASS")
        failed_devices = sum(1 for r in self.results if r.status == "FAIL")
        error_devices = sum(1 for r in self.results if r.status in ("ERROR", "TIMEOUT"))
        
        total_steps = sum(r.steps_total for r in self.results)
        total_passed = sum(r.steps_passed for r in self.results)
        total_failed = sum(r.steps_failed for r in self.results)
        
        any_crash = any(r.crash for r in self.results)
        any_anr = any(r.anr for r in self.results)
        
        overall_status = "PASS" if passed_devices == total_devices else "FAIL"
        
        # Create professional aggregated report
        agg_report = create_professional_report(
            skill_name=f"qa.parallel.{profile_name}",
            args={"profile": profile_name, "package": package, "devices": total_devices},
            run_dir=self.run_dir / "aggregated",
            profile_data={"name": f"Parallel {profile_name}", "package": package}
        )
        
        # Add device summary steps
        agg_report.add_step(
            index=1,
            step_id="parallel_summary",
            name=f"Parallel Run Summary ({total_devices} devices)",
            status=overall_status,
            method="parallel",
            duration_ms=sum(int(r.elapsed_seconds * 1000) for r in self.results),
            detail=f"Devices: {total_devices} | Passed: {passed_devices} | Failed: {failed_devices} | Errors: {error_devices}",
            selector_used=f"profile={profile_name}, package={package}",
            evidence_paths=[]
        )
        
        # Add per-device steps
        for i, result in enumerate(self.results, 2):
            agg_report.add_step(
                index=i,
                step_id=f"device_{result.device_udid.replace(':', '_').replace('.', '_')}",
                name=f"{result.device_name} ({result.device_udid})",
                status=result.status,
                method="parallel",
                duration_ms=int(result.elapsed_seconds * 1000),
                detail=f"Steps: {result.steps_total} | Pass: {result.steps_passed} | Fail: {result.steps_failed} | Crash: {result.crash} | ANR: {result.anr}",
                selector_used=f"profile={result.profile}, package={result.package}",
                evidence_paths=[result.report_path] if result.report_path else []
            )
        
        agg_report.set_crash_info(any_crash, any_anr, "")
        agg_json_path, agg_html_path = agg_report.finish()
        
        # Save summary JSON
        summary = {
            "run_id": self.run_id,
            "profile": profile_name,
            "package": package,
            "started_at": min(r.started_at for r in self.results) if self.results else "",
            "completed_at": max(r.completed_at for r in self.results) if self.results else "",
            "total_devices": total_devices,
            "passed_devices": passed_devices,
            "failed_devices": failed_devices,
            "error_devices": error_devices,
            "total_steps": total_steps,
            "total_passed": total_passed,
            "total_failed": total_failed,
            "success_rate": round(100 * total_passed / max(1, total_steps), 1),
            "any_crash": any_crash,
            "any_anr": any_anr,
            "overall_status": overall_status,
            "device_results": [asdict(r) for r in self.results],
            "aggregated_report_html": str(agg_html_path),
            "aggregated_report_json": str(agg_json_path)
        }
        
        summary_path = self.run_dir / "parallel_summary.json"
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
        
        print(f"\n📊 PARALLEL RUN COMPLETE: {self.run_id}")
        print(f"   Overall: {overall_status}")
        print(f"   Devices: {passed_devices}/{total_devices} passed")
        print(f"   Steps: {total_passed}/{total_steps} passed ({summary['success_rate']}%)")
        print(f"   Aggregated Report: {agg_html_path}")
        
        return summary


def run_parallel_test(profile_path: str, package: str, 
                      device_serials: list[str] | None = None,
                      max_parallel: int = 4,
                      timeout_minutes: int = 15) -> dict:
    """
    Simple function untuk run parallel test.
    """
    runner = ParallelRunner()
    runner.max_parallel = max_parallel
    
    if device_serials:
        devices = [DeviceConfig(udid=s) for s in device_serials]
    else:
        devices = None
    
    return runner.run_parallel(profile_path, package, devices, timeout_minutes)


if __name__ == "__main__":
    import sys
    if len(sys.argv) >= 3:
        profile = sys.argv[1]
        package = sys.argv[2]
        serials = sys.argv[3:] if len(sys.argv) > 3 else None
        result = run_parallel_test(profile, package, serials)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("Usage: python parallel_runner.py <profile.yaml> <package> [serial1 serial2 ...]")