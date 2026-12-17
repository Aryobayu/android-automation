"""
Parallel Runner Skills: Execute QA profile across multiple devices simultaneously.
"""
from __future__ import annotations

import json
from typing import Any

from modules.skills.base import skill, SkillContext
from modules.parallel_runner import run_parallel_test, DeviceConfig, ParallelRunner


@skill(
    "qa.parallel",
    "Run QA profile on multiple devices in parallel",
    '{"profile": "profiles/app_mihon.yaml", "package": "app.mihon", "devices": ["192.168.1.3:40139"], "max_parallel": 2}',
)
def qa_parallel(ctx: SkillContext) -> str:
    """Execute QA profile across multiple devices in parallel."""
    profile_path = ctx.args.get("profile", "profiles/app_mihon.yaml")
    package = str(ctx.args.get("package") or "").strip()
    if not package:
        raise ValueError("argumen wajib: --arg package=<package>")
    
    devices_arg = ctx.args.get("devices")
    if isinstance(devices_arg, str):
        device_serials = [s.strip() for s in devices_arg.split(",") if s.strip()]
    elif isinstance(devices_arg, list):
        device_serials = [str(s).strip() for s in devices_arg if str(s).strip()]
    else:
        device_serials = None  # Auto discover
    
    max_parallel = int(ctx.args.get("max_parallel", 4))
    continue_on_error = bool(ctx.args.get("continue_on_error", True))
    
    # Validate profile exists
    from pathlib import Path
    if not Path(profile_path).exists():
        raise ValueError(f"Profile tidak ditemukan: {profile_path}")
    
    # Add device info to report meta
    ctx.report.set_meta(parallel_run=True, device_count=len(device_serials) if device_serials else "auto")
    
    # Run parallel test
    result = run_parallel_test(
        profile_path=profile_path,
        package=package,
        device_serials=device_serials,
        max_parallel=max_parallel
    )
    
    # Add summary steps to main report
    ctx.step(
        "Parallel Run Started",
        "INFO",
        f"Profile: {result['profile']} | Package: {result['package']} | Devices: {result['total_devices']}",
        []
    )
    
    for i, device_result in enumerate(result.get("device_results", []), 1):
        ctx.step(
            f"Device {i}: {device_result['device_name']} ({device_result['device_udid']})",
            device_result["status"],
            f"Steps: {device_result['steps_passed']}/{device_result['steps_total']} | {device_result['elapsed_seconds']}s",
            [device_result["report_path"]] if device_result.get("report_path") else []
        )
    
    ctx.step(
        "Parallel Run Complete",
        result["overall_status"],
        f"Passed: {result['passed_devices']}/{result['total_devices']} devices | "
        f"Steps: {result['total_passed']}/{result['total_steps']} ({result['success_rate']}%)",
        [result.get("aggregated_report_html", "")]
    )
    
    return json.dumps(result, ensure_ascii=False, indent=2)


@skill(
    "qa.parallel_discover",
    "Discover available devices for parallel testing",
    '{}',
)
def qa_parallel_discover(ctx: SkillContext) -> str:
    """Discover connected ADB devices for parallel testing."""
    runner = ParallelRunner(ctx.cfg)
    devices = runner.discover_devices()
    
    device_list = []
    for d in devices:
        device_list.append({
            "udid": d.udid,
            "name": d.device_name,
            "model": d.model,
            "android": d.platform_version
        })
    
    ctx.step(
        "Device Discovery",
        "PASS" if devices else "FAIL",
        f"Found {len(devices)} device(s)",
        []
    )
    
    return json.dumps({
        "devices": device_list,
        "count": len(devices)
    }, ensure_ascii=False, indent=2)


@skill(
    "qa.parallel_validate",
    "Validate device configs for parallel run",
    '{"devices": ["192.168.1.3:40139"], "profile": "profiles/app_mihon.yaml", "package": "app.mihon"}',
)
def qa_parallel_validate(ctx: SkillContext) -> str:
    """Validate device configs and profile before parallel run."""
    devices_arg = ctx.args.get("devices", [])
    if isinstance(devices_arg, str):
        device_serials = [s.strip() for s in devices_arg.split(",")]
    else:
        device_serials = [str(s) for s in devices_arg]
    
    profile_path = ctx.args.get("profile", "profiles/app_mihon.yaml")
    package = ctx.args.get("package", "")
    
    from pathlib import Path
    errors = []
    
    # Check profile
    if not Path(profile_path).exists():
        errors.append(f"Profile not found: {profile_path}")
    
    # Check package
    if not package:
        errors.append("Package required")
    
    # Check devices
    if not device_serials:
        errors.append("No devices specified")
    else:
        runner = ParallelRunner(ctx.cfg)
        available = runner.discover_devices()
        available_udids = {d.udid for d in available}
        
        for serial in device_serials:
            if serial not in available_udids:
                errors.append(f"Device not connected: {serial}")
    
    valid = len(errors) == 0
    ctx.step(
        "Parallel Config Validation",
        "PASS" if valid else "FAIL",
        "All checks passed" if valid else "; ".join(errors),
        []
    )
    
    return json.dumps({
        "valid": valid,
        "errors": errors,
        "devices": device_serials,
        "profile": profile_path,
        "package": package
    }, ensure_ascii=False, indent=2)