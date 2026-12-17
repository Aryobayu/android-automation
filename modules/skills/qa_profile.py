"""
Generic YAML Profile Executor with Self-Healing Chain:
Cache (SQLite) → XML (HybridPerception) → Vision Fallback (Real LLM)
"""
from __future__ import annotations

import asyncio
import base64
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

from modules.skills.base import skill, SkillContext
from modules.report_professional import create_professional_report
from modules.flow import run_action as flow_run_action
from modules.vision_healer import VisionHealer, VisionResult


@dataclass
class ProfileStep:
    """Single step from YAML profile."""
    step_id: str
    name: str
    action: str  # tap_text, tap_id, tap_desc, tap_xy, swipe, wait, assert_text, etc.
    target: str = ""  # Semantic description for self-healing
    selector: dict = field(default_factory=dict)  # text, desc, resource_id, contains
    verify: dict = field(default_factory=dict)  # assert_text, assert_id, etc.
    retry: int = 3
    wait_after: float = 1.0
    screenshot: bool = True


@dataclass
class StepResult:
    """Result of executing a step."""
    step_id: str
    name: str
    status: str  # PASS, FAIL, SKIP
    method_used: str  # cache, xml, vision, fallback
    duration_ms: int
    detail: str
    evidence: list[str] = field(default_factory=list)
    selector_used: str = ""


class SelfHealingExecutor:
    """
    Executes profile steps with self-healing chain:
    1. Cache lookup (SQLite) - zero-token fast path
    2. XML/HybridPerception - semantic element find
    3. Vision fallback - LLM + screenshot analysis
    4. Record result to cache
    """

    def __init__(self, ctx: SkillContext, profile: dict):
        self.ctx = ctx
        self.profile = profile
        self.package = str(profile.get("package", ""))
        self.steps: list[ProfileStep] = []
        self.results: list[StepResult] = []
        self._cache = None
        self._hybrid_perception = None
        self._init_modules()

    def _init_modules(self):
        """Initialize cache, hybrid perception, and vision healer."""
        # Initialize selector cache
        try:
            from modules.memory_cache import get_selector_cache
            self._cache = asyncio.run(get_selector_cache())
        except Exception:
            self._cache = None

        # Initialize hybrid perception
        try:
            from modules.perception_hybrid import HybridPerception
            self._hybrid_perception = HybridPerception(self.ctx.device.d, self.ctx.cfg.get("perception", {}))
        except Exception:
            self._hybrid_perception = None

        # Initialize vision healer (real LLM-based)
        try:
            self._vision_healer = VisionHealer(self.ctx.cfg.get("perception", {}))
        except Exception:
            self._vision_healer = None

    def parse_profile(self) -> list[ProfileStep]:
        """Parse YAML profile into ProfileStep objects."""
        raw_steps = self.profile.get("steps", [])
        for i, step in enumerate(raw_steps):
            step_id = str(step.get("id") or step.get("step_id") or f"step_{i+1}")
            self.steps.append(ProfileStep(
                step_id=step_id,
                name=str(step.get("name") or step_id),
                action=str(step.get("action", "")),
                target=str(step.get("target", "")),
                selector=step.get("selector", {}),
                verify=step.get("verify", {}),
                retry=int(step.get("retry", 3)),
                wait_after=float(step.get("wait_after", 1.0)),
                screenshot=bool(step.get("screenshot", True)),
            ))
        return self.steps

    async def _get_cached_selector(self, step_id: str, element_id: str) -> Optional[dict]:
        """Try to get selector from SQLite cache."""
        if not self._cache:
            return None
        try:
            cached = await self._cache.get_cached_selector(step_id, self.package, element_id)
            if cached and cached.get("selector"):
                return cached
        except Exception:
            pass
        return None

    async def _record_cache_success(self, step_id: str, element_id: str, selector: str, coordinates: tuple = None):
        """Record successful selector to cache."""
        if not self._cache:
            return
        try:
            await self._cache.record_success(
                step_id=step_id,
                package=self.package,
                element_id=element_id,
                selector=selector,
                coordinates=coordinates
            )
        except Exception:
            pass

    async def _record_cache_failure(self, step_id: str, element_id: str, selector: str):
        """Record failed selector attempt."""
        if not self._cache:
            return
        try:
            await self._cache.record_failure(step_id, self.package, element_id, selector)
        except Exception:
            pass

    def _find_element_xml(self, selector: dict) -> Optional[Any]:
        """Find element using XML/HybridPerception (no LLM)."""
        try:
            # Use perception's find method
            element = self.ctx.perception.find(**selector)
            return element
        except Exception:
            pass
        return None

    def _find_element_by_target(self, target: str) -> Optional[Any]:
        """Find element by semantic target description using XML."""
        if not self._hybrid_perception:
            return None
        try:
            # Get UI tree and find matching element
            elements = self._hybrid_perception._get_interactive_elements()
            target_lower = target.lower()
            
            # Try exact text match first
            for elem in elements:
                text = elem.get("text", "").lower()
                desc = elem.get("desc", "").lower()
                if target_lower in text or target_lower in desc:
                    # Convert to UIElement
                    from modules.perception import UIElement
                    bounds = elem.get("bounds", (0,0,0,0))
                    return UIElement(
                        text=elem.get("text", ""),
                        desc=elem.get("desc", ""),
                        resource_id=elem.get("resource_id", ""),
                        bounds=bounds,
                        clickable=elem.get("clickable", False),
                        center=((bounds[0]+bounds[2])//2, (bounds[1]+bounds[3])//2)
                    )
            
            # Try partial match
            for elem in elements:
                text = elem.get("text", "").lower()
                desc = elem.get("desc", "").lower()
                if any(word in text or word in desc for word in target_lower.split() if len(word) > 2):
                    from modules.perception import UIElement
                    bounds = elem.get("bounds", (0,0,0,0))
                    return UIElement(
                        text=elem.get("text", ""),
                        desc=elem.get("desc", ""),
                        resource_id=elem.get("resource_id", ""),
                        bounds=bounds,
                        clickable=elem.get("clickable", False),
                        center=((bounds[0]+bounds[2])//2, (bounds[1]+bounds[3])//2)
                    )
        except Exception:
            pass
        return None

    def _execute_action(self, step: ProfileStep) -> tuple[bool, str]:
        """Execute the action using flow's run_action (handles all flow actions).
        Flattens selector into step dict for flow compatibility.
        """
        try:
            # Build step dict for flow: merge selector fields to top level
            flow_step = {
                "action": step.action,
                "name": step.name,
                "retry": step.retry,
                "wait_after": step.wait_after,
                "screenshot": step.screenshot,
                **step.selector,  # Flatten selector: text, resource_id, desc, contains, direction, scale, etc.
                **step.verify,    # Flatten verify: text, contains, resource_id for assertions
            }
            
            # Use flow's run_action which handles: open_app, tap_find, tap_text, tap_id, 
            # tap_desc, tap_xy, swipe, wait, press, assert_text, assert_id, screenshot, 
            # dismiss_dialogs, wait_text, wait_stable, log, home, etc.
            detail, evidence = flow_run_action(self.ctx, step.action, flow_step)
            return True, detail
        except Exception as exc:
            return False, f"{step.action} failed: {exc}"

    async def execute_step(self, step: ProfileStep) -> StepResult:
        """Execute a single step with self-healing retry:
        1. Try flow action directly (uses XML selector from YAML)
        2. If fails and has target, try semantic search + retry
        3. Record successful selector to cache for next run
        """
        start_time = time.time()
        method_used = "xml"
        selector_used = str(step.selector)
        success = False
        detail = ""
        
        element_id = step.selector.get("text", step.target) or step.step_id
        
        # --- Attempt 1: Direct flow action with YAML selector ---
        try:
            success, action_detail = self._execute_action(step)
            if success:
                detail = f"📋 XML → {action_detail}"
                method_used = "xml"
            else:
                method_used = "xml_failed"
        except Exception as exc:
            method_used = "xml_error"
            detail = f"XML error: {exc}"
        
        # --- Attempt 2: Semantic retry if failed ---
        if not success and step.target:
            method_used = "semantic"
            element = self._find_element_by_target(step.target)
            if element:
                # Inject semantic selector and retry
                original_selector = step.selector.copy()
                if hasattr(element, 'resource_id') and element.resource_id:
                    step.selector = {"resource_id": element.resource_id}
                    selector_used = f"semantic:{step.target} → id:{element.resource_id}"
                elif element.text:
                    step.selector = {"text": element.text}
                    selector_used = f"semantic:{step.target} → text:{element.text}"
                else:
                    step.selector = original_selector
                    selector_used = "semantic_not_found"
                
                try:
                    success, action_detail = self._execute_action(step)
                    if success:
                        detail = f"🎯 Semantic '{step.target}' → {action_detail}"
                        method_used = "semantic"
                    else:
                        method_used = "semantic_failed"
                        step.selector = original_selector
                except Exception as exc:
                    method_used = "semantic_error"
                    step.selector = original_selector
            else:
                method_used = "semantic_not_found"
        
        # --- Attempt 3: Vision fallback (Real LLM) ---
        if not success and self.ctx.cfg.get("perception", {}).get("mode") in ("hybrid", "vision_only"):
            method_used = "vision"
            if self._vision_healer:
                try:
                    # Build UI context from current screen
                    ui_context = ""
                    if self._hybrid_perception:
                        ui_context = self._hybrid_perception.get_ui_tree_for_llm(max_elements=20)
                    
                    # Use vision healer to find element
                    vision_result: VisionResult = self._vision_healer.find_element(
                        self.ctx.device.d, 
                        step.target, 
                        ui_context
                    )
                    
                    if vision_result.found and vision_result.confidence > 0.5:
                        if vision_result.coordinates:
                            x, y = vision_result.coordinates
                            self.ctx.actions.tap_xy(x, y)
                            success = True
                            selector_used = f"vision:{vision_result.selector or 'coordinates'}"
                            detail = f"👁️ Vision ({vision_result.confidence:.0%}) → tap ({x},{y})"
                            method_used = "vision"
                        elif vision_result.selector:
                            # Try the suggested selector
                            step.selector = self._parse_selector(vision_result.selector)
                            success, action_detail = self._execute_action(step)
                            if success:
                                selector_used = f"vision:{vision_result.selector}"
                                detail = f"👁️ Vision selector → {action_detail}"
                                method_used = "vision"
                            else:
                                method_used = "vision_selector_failed"
                        else:
                            method_used = "vision_no_actionable"
                    else:
                        method_used = "vision_not_found"
                        
                except Exception as e:
                    method_used = "vision_error"
            else:
                method_used = "vision_unavailable"

        # Record result to cache
        if success and selector_used and selector_used not in ("xml_failed", "semantic_not_found", "vision_failed"):
            await self._record_cache_success(step.step_id, element_id, selector_used)
        elif not success and selector_used:
            await self._record_cache_failure(step.step_id, element_id, selector_used)

        # Wait after action
        if success:
            time.sleep(step.wait_after)

        # Take screenshot if requested
        evidence = []
        if step.screenshot:
            try:
                shot_name = f"{step.step_id}_{int(time.time())}"
                path = self.ctx.shot(shot_name)
                evidence.append(path)
            except Exception:
                pass

        duration_ms = int((time.time() - start_time) * 1000)
        
        return StepResult(
            step_id=step.step_id,
            name=step.name,
            status="PASS" if success else "FAIL",
            method_used=method_used,
            duration_ms=duration_ms,
            detail=detail or f"Failed: {method_used}",
            evidence=evidence,
            selector_used=selector_used
        )

    def _capture_screenshot_base64(self) -> str:
        """Capture screenshot as base64."""
        png_bytes = self.ctx.device.d.screenshot()
        return base64.b64encode(png_bytes).decode('utf-8')

    def _parse_selector(self, selector_str: str) -> dict:
        """Parse selector string like 'text:Chapter' or 'id:btn_submit' into dict."""
        if not selector_str:
            return {}
        if selector_str.startswith("text:"):
            return {"text": selector_str[5:]}
        elif selector_str.startswith("id:"):
            return {"resource_id": selector_str[3:]}
        elif selector_str.startswith("desc:"):
            return {"desc": selector_str[5:]}
        elif selector_str.startswith("contains:"):
            return {"contains": selector_str[9:]}
        return {"text": selector_str}

    async def run_profile(self) -> dict:
        """Run all profile steps with screen recording."""
        self.parse_profile()
        
        # Clear logcat at start
        self.ctx.device.shell("logcat -c")
        
        # Start screen recording
        record_proc = None
        video_path = None
        try:
            record_proc = self.ctx.device.start_record(seconds=180)  # 3 min max
            time.sleep(1)  # Let recording start
        except Exception:
            record_proc = None
        
        overall_start = time.time()
        
        for step in self.steps:
            result = await self.execute_step(step)
            self.results.append(result)
            
            # Add to report
            self.ctx.step(
                result.name,
                result.status,
                f"[{result.method_used}] {result.detail}",
                result.evidence,
                result.duration_ms
            )
            
            if result.status == "FAIL":
                # Check if we should continue or abort
                if not self.profile.get("continue_on_error", False):
                    break
        
        # Stop screen recording
        video_evidence = []
        video_path_str = None
        if record_proc:
            try:
                video_path = self.ctx.device.finish_record(record_proc)
                if video_path and Path(video_path).exists():
                    video_path_str = str(video_path)
                    # Copy video to run directory for embedding
                    run_video_path = self.ctx.run_dir / "screenrecord.mp4"
                    import shutil
                    shutil.copy2(video_path, run_video_path)
                    video_evidence = ["screenrecord.mp4"]
            except Exception:
                pass
        
        # Final crash/ANR check
        log = self.ctx.device.shell("logcat -d -t 1000")
        crash = "FATAL EXCEPTION" in log and self.package in log
        anr = f"ANR in {self.package}" in log
        
        self.ctx.step(
            "Crash/ANR Check",
            "PASS" if not (crash or anr) else "FAIL",
            "No crash/ANR detected" if not (crash or anr) else f"Crash={crash}, ANR={anr}",
            [self.ctx.shot("final_crash_check")] + video_evidence
        )
        
        elapsed = round(time.time() - overall_start, 1)
        
        passed = sum(1 for r in self.results if r.status == "PASS")
        total = len(self.results)
        
        return {
            "package": self.package,
            "profile": self.profile.get("name", "unnamed"),
            "verdict": "PASS" if passed == total and not crash and not anr else "FAIL",
            "elapsed_seconds": elapsed,
            "steps_total": total,
            "steps_passed": passed,
            "steps_failed": total - passed,
            "crash": crash,
            "anr": anr,
            "video_path": video_path_str,
            "results": [
                {
                    "step_id": r.step_id,
                    "name": r.name,
                    "status": r.status,
                    "method": r.method_used,
                    "duration_ms": r.duration_ms,
                    "detail": r.detail,
                    "selector": r.selector_used,
                    "evidence": r.evidence
                }
                for r in self.results
            ]
        }


@skill(
    "qa.profile",
    "Execute generic QA test from YAML profile with self-healing (Cache→XML→Vision)",
    '{"profile": "profiles/demo_wikipedia.yaml", "package": "org.wikipedia", "continue_on_error": true}',
)
def qa_profile(ctx) -> str:
    """Execute QA test from YAML profile with self-healing."""
    profile_path = ctx.args.get("profile", "profiles/demo_wikipedia.yaml")
    
    # Load profile
    try:
        profile_data = yaml.safe_load(Path(profile_path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"Failed to load profile {profile_path}: {exc}")
    
    # Override package from args if provided
    if ctx.args.get("package"):
        profile_data["package"] = ctx.args["package"]
    
    # Execute
    executor = SelfHealingExecutor(ctx, profile_data)
    result = asyncio.run(executor.run_profile())
    
    # Generate professional report with unique names to avoid collision
    prof_report = create_professional_report(
        skill_name=ctx.report.skill,
        args=ctx.args,
        run_dir=ctx.run_dir,
        profile_data=profile_data,
        embed_screenshots=True,
    )
    
    # Set meta info
    prof_report.set_meta(
        device=ctx.report.meta.get("device", {}),
        app={"package": result.get("package", ""), "profile": profile_data.get("name", "")}
    )
    prof_report.set_crash_info(
        crash=result.get("crash", False),
        anr=result.get("anr", False),
        logcat=ctx.device.shell("logcat -d -t 1000") if hasattr(ctx, 'device') else ""
    )
    
    # Add steps to professional report
    for i, step_result in enumerate(result.get("results", []), 1):
        prof_report.add_step(
            index=i,
            step_id=step_result["step_id"],
            name=step_result["name"],
            status=step_result["status"],
            method=step_result.get("method", "unknown"),
            duration_ms=step_result.get("duration_ms", 0),
            detail=step_result.get("detail", ""),
            selector_used=step_result.get("selector", ""),
            evidence_paths=step_result.get("evidence", []),
        )
    
    # Final crash check step
    prof_report.add_step(
        index=len(result.get("results", [])) + 1,
        step_id="crash_check",
        name="Crash/ANR Check",
        status="PASS" if not (result.get("crash", False) or result.get("anr", False)) else "FAIL",
        method="logcat",
        duration_ms=0,
        detail="No crash/ANR detected" if not (result.get("crash", False) or result.get("anr", False)) else f"Crash={result.get('crash', False)}, ANR={result.get('anr', False)}",
        selector_used="",
        evidence_paths=[ctx.shot("final_crash_check")],
    )
    
    # Finish professional report with unique names
    prof_json_path = ctx.run_dir / "result_professional.json"
    prof_html_path = ctx.run_dir / "report_professional.html"
    
    # Write professional JSON
    prof_payload = {
        "skill": ctx.report.skill,
        "args": ctx.args,
        "profile": profile_data.get("name", ""),
        "package": result.get("package", ""),
        "started_at": prof_report.started_iso,
        "elapsed_seconds": result.get("elapsed_seconds", 0),
        "counts": prof_report.counts(),
        "method_counts": prof_report.method_counts(),
        "meta": prof_report.meta,
        "device": prof_report.device_info,
        "app": prof_report.app_info,
        "crash": prof_report.crash_detected,
        "anr": prof_report.anr_detected,
        "logcat_snippet": prof_report.logcat_snippet,
        "steps": [s.as_dict() for s in prof_report.steps],
    }
    prof_json_path.write_text(json.dumps(prof_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    
    # Write professional HTML
    prof_html_path.write_text(prof_report._render_html(result.get("elapsed_seconds", 0)), encoding="utf-8")
    
    # Also update the standard report for compatibility
    ctx.report.set_meta(professional_report=prof_html_path.name)
    
    return json.dumps({
        **result,
        "professional_report": str(prof_html_path),
        "professional_json": str(prof_json_path),
    }, ensure_ascii=False, indent=2)


@skill(
    "qa.profile_list",
    "List available QA profiles",
    '{}',
)
def qa_profile_list(ctx) -> str:
    """List available YAML profiles."""
    profiles_dir = Path("profiles")
    if not profiles_dir.exists():
        return json.dumps({"profiles": [], "message": "profiles/ directory not found"}, ensure_ascii=False)
    
    profiles = []
    for path in profiles_dir.glob("*.yaml"):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            profiles.append({
                "file": path.name,
                "name": data.get("name", path.stem),
                "package": data.get("package", ""),
                "description": data.get("description", ""),
                "steps": len(data.get("steps", []))
            })
        except Exception:
            pass
    
    return json.dumps({"profiles": profiles}, ensure_ascii=False, indent=2)


@skill(
    "qa.profile_validate",
    "Validate YAML profile syntax",
    '{"profile": "profiles/demo_wikipedia.yaml"}',
)
def qa_profile_validate(ctx) -> str:
    """Validate YAML profile without executing."""
    profile_path = ctx.args.get("profile", "profiles/demo_wikipedia.yaml")
    
    try:
        data = yaml.safe_load(Path(profile_path).read_text(encoding="utf-8"))
        
        # Validate structure
        errors = []
        if not data.get("name"):
            errors.append("Missing 'name'")
        if not data.get("package"):
            errors.append("Missing 'package'")
        if not data.get("steps"):
            errors.append("Missing 'steps'")
        else:
            for i, step in enumerate(data["steps"]):
                if not step.get("action"):
                    errors.append(f"Step {i}: missing 'action'")
                if not step.get("step_id") and not step.get("id"):
                    errors.append(f"Step {i}: missing 'id' or 'step_id'")
        
        return json.dumps({
            "valid": len(errors) == 0,
            "errors": errors,
            "profile": data.get("name", ""),
            "package": data.get("package", ""),
            "steps": len(data.get("steps", []))
        }, ensure_ascii=False, indent=2)
        
    except Exception as exc:
        return json.dumps({
            "valid": False,
            "errors": [str(exc)]
        }, ensure_ascii=False, indent=2)