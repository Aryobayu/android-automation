"""
Vision Self-Healing: LLM analyzes screenshot + UI context → returns tap coordinates/selector.
Integrates with Nemotron-3-Ultra for visual element detection.
"""
from __future__ import annotations

import base64
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import httpx


@dataclass
class VisionResult:
    """Result from vision analysis."""
    found: bool
    coordinates: tuple[int, int] | None = None
    selector: str = ""
    confidence: float = 0.0
    reasoning: str = ""
    alternative_selectors: list[str] = None

    def __post_init__(self):
        if self.alternative_selectors is None:
            self.alternative_selectors = []


class VisionHealer:
    """
    Uses LLM (Nemotron-3-Ultra) to analyze screenshot and find elements
    when XML/selector methods fail.
    
    Flow:
    1. Capture screenshot as base64
    2. Build prompt with target description + UI context
    3. Call vision model
    4. Parse response for coordinates/selector
    5. Return VisionResult
    """

    def __init__(self, config: dict | None = None):
        self.config = config or {}
        self.api_base = os.getenv("OPENAI_BASE_URL", "https://integrate.api.nvidia.com/v1")
        self.api_key = os.getenv("OPENAI_API_KEY", "")
        self.model = self.config.get("vision_model", "nvidia/nemotron-3-ultra-550b-a55b")
        self.max_tokens = self.config.get("max_tokens", 1000)
        self.temperature = self.config.get("temperature", 0.1)
        self.timeout = self.config.get("timeout", 30)
        
        # Prompt templates
        self.system_prompt = """You are an expert mobile QA engineer analyzing Android app screenshots.
Given a screenshot and a target element description, identify the exact tap coordinates (x,y) 
and/or the best selector (text, resource-id, content-desc) to interact with that element.

Return ONLY valid JSON in this exact format:
{
  "found": true/false,
  "coordinates": [x, y] or null,
  "selector": "text:xxx" or "id:xxx" or "desc:xxx" or "",
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation",
  "alternative_selectors": ["selector1", "selector2"]
}

Rules:
- coordinates must be within screen bounds (0-720, 0-1650 for typical phone)
- prefer text-based selectors over coordinates (more resilient)
- confidence > 0.7 for high confidence
- if element not visible, return found: false"""

    def _capture_screenshot_base64(self, device) -> str:
        """Capture screenshot from device as base64."""
        try:
            png_bytes = device.screenshot()
            return base64.b64encode(png_bytes).decode('utf-8')
        except Exception:
            # Fallback: try adb
            import subprocess
            result = subprocess.run(
                ["adb", "exec-out", "screencap", "-p"],
                capture_output=True, timeout=10
            )
            if result.stdout:
                return base64.b64encode(result.stdout).decode('utf-8')
            return ""

    def _build_prompt(self, target_description: str, ui_context: str = "") -> str:
        """Build prompt for vision model."""
        prompt = f"""Target element: "{target_description}"

UI Context (from XML):
{ui_context if ui_context else "No XML context available"}

Analyze the screenshot and find the best way to interact with this element.
Return JSON only."""
        return prompt

    def _call_vision_api(self, screenshot_b64: str, prompt: str) -> Optional[dict]:
        """Call vision API (Nemotron-3-Ultra via NVIDIA)."""
        if not self.api_key:
            return None
            
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": self.system_prompt},
                    {
                        "role": "user", 
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{screenshot_b64}",
                                    "detail": "high"
                                }
                            }
                        ]
                    }
                ],
                "max_tokens": self.max_tokens,
                "temperature": self.temperature
            }
            
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    json=payload
                )
                
            if response.status_code == 200:
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                return self._parse_response(content)
            else:
                print(f"Vision API error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            print(f"Vision API call failed: {e}")
            return None

    def _parse_response(self, content: str) -> Optional[dict]:
        """Parse JSON response from vision model."""
        try:
            # Extract JSON from response (might have markdown)
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            return json.loads(content)
        except Exception:
            return None

    def find_element(self, device, target_description: str, 
                     ui_context: str = "") -> VisionResult:
        """
        Main entry: find element using vision fallback.
        
        Args:
            device: uiautomator2 device object
            target_description: Human description of target (e.g., "Chapter button", "Search icon")
            ui_context: Optional XML UI tree context
            
        Returns:
            VisionResult with coordinates/selector
        """
        # Capture screenshot
        screenshot_b64 = self._capture_screenshot_base64(device)
        if not screenshot_b64:
            return VisionResult(found=False, reasoning="Failed to capture screenshot")
        
        # Build prompt
        prompt = self._build_prompt(target_description, ui_context)
        
        # Call vision API
        result = self._call_vision_api(screenshot_b64, prompt)
        if not result:
            return VisionResult(found=False, reasoning="Vision API unavailable or failed")
        
        # Parse result
        coords = result.get("coordinates")
        if coords and isinstance(coords, list) and len(coords) == 2:
            coords = tuple(coords)
        
        return VisionResult(
            found=result.get("found", False),
            coordinates=coords,
            selector=result.get("selector", ""),
            confidence=result.get("confidence", 0.0),
            reasoning=result.get("reasoning", ""),
            alternative_selectors=result.get("alternative_selectors", [])
        )

    def find_element_with_retry(self, device, target_description: str,
                                ui_context: str = "", max_retries: int = 2) -> VisionResult:
        """Find element with retry logic."""
        for attempt in range(max_retries + 1):
            result = self.find_element(device, target_description, ui_context)
            if result.found and result.confidence > 0.5:
                return result
            if attempt < max_retries:
                import time
                time.sleep(1)
        return result


# Convenience function for integration
def vision_fallback_find(device, target: str, config: dict | None = None, 
                         ui_context: str = "") -> VisionResult:
    """Simple function for vision fallback integration."""
    healer = VisionHealer(config)
    return healer.find_element(device, target, ui_context)


if __name__ == "__main__":
    # Test with connected device
    import uiautomator2 as u2
    d = u2.connect("192.168.1.3:40139")
    healer = VisionHealer()
    result = healer.find_element(d, "Chapter button")
    print(f"Found: {result.found}, Coords: {result.coordinates}, Selector: {result.selector}")
    print(f"Confidence: {result.confidence}, Reasoning: {result.reasoning}")