"""
Hybrid Perception Engine: XML UI Tree + Vision Fallback
Extracts UI hierarchy from XML (Appium/uiautomator2) → concise summary of interactive elements.
Text model (Nemotron-3-Ultra) for action planning using UI Tree.
Vision model ONLY when: (a) element not in XML, (b) click/self-healing failure, or (c) Verifier phase.
"""
from __future__ import annotations

import base64
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
import time

from modules.perception import UIElement, Perception

try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

try:
    from PIL import Image
    import base64
    import io
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


BOUNDS_RE = re.compile(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")


@dataclass
class UIElementSummary:
    """Token-efficient UI element summary for LLM planner."""
    text: str = ""
    desc: str = ""
    resource_id: str = ""
    cls: str = ""
    bounds: tuple[int, int, int, int] = (0, 0, 0, 0)
    clickable: bool = False
    scrollable: bool = False
    editable: bool = False
    checkable: bool = False
    checked: bool = False
    long_clickable: bool = False
    resource_id_short: str = ""
    text_short: str = ""
    desc_short: str = ""

    @property
    def identifier(self) -> str:
        """Unique identifier for caching."""
        parts = []
        if self.resource_id:
            parts.append(f"id:{self.resource_id.split('/')[-1]}")
        if self.text:
            parts.append(f"text:{self.text[:30]}")
        if self.desc:
            parts.append(f"desc:{self.desc[:30]}")
        if self.bounds != (0, 0, 0, 0):
            x1, y1, x2, y2 = self.bounds
            parts.append(f"bounds:{x1},{y1},{x2},{y2}")
        return "|".join(parts) if parts else f"elem_{id(self)}"


@dataclass
class UISummary:
    """Token-efficient UI tree summary for LLM planner."""
    package: str = ""
    activity: str = ""
    screen_size: tuple[int, int] = (0, 0)
    elements: list = field(default_factory=list)
    clickable_count: int = 0
    scrollable_count: int = 0
    editable_count: int = 0
    timestamp: float = 0.0

    def to_dict(self) -> dict:
        return {
            "package": self.package,
            "activity": self.activity,
            "screen_size": list(self.screen_size),
            "element_count": len(self.elements),
            "clickable_count": sum(1 for e in self.elements if e.get("clickable")),
            "scrollable_count": sum(1 for e in self.elements if e.get("scrollable")),
            "editable_count": sum(1 for e in self.elements if e.get("editable")),
            "elements": self.elements[:50],
        }

    def to_compact_string(self, max_elements: int = 30) -> str:
        """Compact string representation for LLM prompt."""
        lines = [
            f"Package: {self.package}",
            f"Activity: {self.activity}",
            f"Screen: {self.screen_size[0]}x{self.screen_size[1]}",
            f"Elements: {len(self.elements)} (showing {min(len(self.elements), 30)})",
            ""
        ]
        for i, elem in enumerate(self.elements[:30]):
            parts = []
            if elem.get("text"):
                parts.append(f"text:{elem['text'][:40]}")
            if elem.get("desc"):
                parts.append(f"desc:{elem['desc'][:30]}")
            if elem.get("resource_id"):
                parts.append(f"id:{elem['resource_id'].split('/')[-1]}")
            if elem.get("clickable"):
                parts.append("clickable")
            if elem.get("editable"):
                parts.append("editable")
            if elem.get("scrollable"):
                parts.append("scrollable")
            if elem.get("checkable"):
                parts.append("checkable")
            
            bounds = elem.get("bounds", [0,0,0,0])
            if bounds != [0,0,0,0]:
                parts.append(f"bounds:{elem['bounds']}")
            
            tags = []
            if elem.get("clickable"): tags.append("👆")
            if elem.get("editable"): tags.append("✏️")
            if elem.get("scrollable"): tags.append("📜")
            if elem.get("checkable"): tags.append("☑️")
            tag_str = f" [{' '.join(tags)}]" if tags else ""
            
            lines.append(f"  {i+1}. {' | '.join(filter(None, parts))}{tag_str}")
        if len(self.elements) > 30:
            lines.append(f"  ... and {len(self.elements) - 30} more elements")
        return "\n".join(lines)


class HybridPerception:
    """
    Hybrid Perception Engine: XML UI Tree + Vision Fallback.
    
    Strategy:
    1. Parse XML hierarchy from uiautomator2 → extract interactive elements
    2. Create token-efficient summary for LLM planner (text model)
    3. Vision model ONLY when:
       - Element not found in XML
       - Click/self-healing failure
       - Verifier phase (visual validation)
    """
    
    def __init__(self, device, config: dict | None = None):
        self.perception = Perception(device)
        self.device = device
        self.config = {
            "xml_summary_max_tokens": 2000,
            "vision_fallback_triggers": [
                "element_not_found",
                "click_failure",
                "verifier_phase"
            ],
            "vision_model": "nemotron-3-ultra",
            "max_elements_in_summary": 30,
            "xml_summary_max_tokens": 2000,
        }
        if isinstance(config, dict):
            self.config.update(config)
        
        self._last_ui_summary: Any = None
        self._last_screenshot: bytes | None = None
        self._interactive_elements_cache: list = []
        self._cache_timestamp: float = 0
        self._cache_ttl: float = 1.0  # 1 second cache TTL

    def _parse_bounds(self, bounds_str: str) -> tuple[int, int, int, int]:
        """Parse bounds string [x1,y1][x2,y2] → (x1,y1,x2,y2)."""
        match = re.search(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", bounds_str or "")
        if match:
            return tuple(int(g) for g in match.groups())
        return (0, 0, 0, 0)

    def _get_interactive_elements(self) -> list[dict]:
        """Get all interactive elements from current UI hierarchy."""
        xml = self.device.dump_hierarchy()
        root = ET.fromstring(xml)
        elements = []
        
        for node in root.iter("node"):
            pkg = node.get("package", "")
            if pkg == "com.android.systemui":
                continue
            
            bounds_str = node.get("bounds", "")
            bounds_match = re.search(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", bounds_str)
            bounds = tuple(int(g) for g in bounds_match.groups()) if bounds_match else (0,0,0,0)
            
            text = node.get("text", "") or ""
            desc = node.get("content-desc", "") or ""
            res_id = node.get("resource-id", "") or ""
            cls = node.get("class", "") or ""
            pkg = node.get("package", "") or ""
            clickable = node.get("clickable") == "true"
            scrollable = node.get("scrollable") == "true"
            editable = node.get("editable") == "true"
            checkable = node.get("checkable") == "true"
            long_clickable = node.get("long-clickable") == "true"
            enabled = node.get("enabled") == "true"
            
            # Only keep interactive or informative elements
            if not any([text, desc, clickable, editable, scrollable, 
                       node.get("checkable") == "true",
                       node.get("long-clickable") == "true"]):
                continue
            
            elements.append({
                "text": text,
                "desc": desc,
                "resource_id": res_id,
                "class": cls,
                "package": pkg,
                "bounds": bounds,
                "clickable": clickable,
                "scrollable": scrollable,
                "editable": editable,
                "checkable": node.get("checkable") == "true",
                "long_clickable": long_clickable,
                "enabled": enabled,
            })
        return elements

    def get_ui_tree_for_llm(self, max_elements: int = 30) -> str:
        """Get compact UI tree string for LLM planner (text model)."""
        elements = self._get_interactive_elements()
        elements = elements[:30]
        
        lines = [
            f"Package: {self.get_current_package()}",
            f"Activity: {self.get_current_activity()}",
            f"Screen: 720x1650",
            f"Elements: {len(self._get_interactive_elements())} (showing {min(len(self._get_interactive_elements()), 30)})",
            ""
        ]
        
        for i, elem in enumerate(elements[:30]):
            parts = []
            if elem.get("text"):
                parts.append(f"text:{elem['text'][:40]}")
            if elem.get("desc"):
                parts.append(f"desc:{elem['desc'][:30]}")
            if elem.get("resource_id"):
                parts.append(f"id:{elem['resource_id'].split('/')[-1]}")
            if elem.get("clickable"):
                parts.append("clickable")
            if elem.get("editable"):
                parts.append("editable")
            if elem.get("scrollable"):
                parts.append("scrollable")
            if elem.get("checkable"):
                parts.append("checkable")
            
            bounds = elem.get("bounds", [0,0,0,0])
            if bounds != [0,0,0,0]:
                parts.append(f"bounds:{elem['bounds']}")
            
            tags = []
            if elem.get("clickable"): tags.append("👆")
            if elem.get("editable"): tags.append("✏️")
            if elem.get("scrollable"): tags.append("📜")
            if elem.get("checkable"): tags.append("☑️")
            tag_str = f" [{' '.join(tags)}]" if tags else ""
            
            lines.append(f"  {i+1}. {' | '.join(filter(None, parts))}{tag_str}")
        
        if len(elements) > 30:
            lines.append(f"  ... and {len(elements) - 30} more elements")
        
        return "\n".join(lines)

    def _get_interactive_elements(self) -> list[dict]:
        """Get cached interactive elements with TTL."""
        current_time = time.time()
        if (current_time - self._cache_timestamp) > self._cache_ttl:
            self._interactive_elements_cache = self._get_interactive_elements()
            self._cache_timestamp = time.time()
        return self._interactive_elements_cache

    def get_current_package(self) -> str:
        return self.device.app_current().get("package", "")

    def get_current_activity(self) -> str:
        return self.device.app_current().get("activity", "")

    def get_ui_tree_for_llm(self, max_elements: int = 30) -> str:
        """Get compact UI tree string for LLM planner (text model)."""
        elements = self._get_interactive_elements()
        elements = elements[:30]
        
        lines = [
            f"Package: {self.get_current_package()}",
            f"Activity: {self.get_current_activity()}",
            f"Screen: 720x1650",
            f"Elements: {len(self._get_interactive_elements())} (showing {min(len(self._get_interactive_elements()), 30)})",
            ""
        ]
        
        for i, elem in enumerate(elements[:30]):
            parts = []
            if elem.get("text"):
                parts.append(f"text:{elem['text'][:40]}")
            if elem.get("desc"):
                parts.append(f"desc:{elem['desc'][:30]}")
            if elem.get("resource_id"):
                parts.append(f"id:{elem['resource_id'].split('/')[-1]}")
            if elem.get("clickable"):
                parts.append("clickable")
            if elem.get("editable"):
                parts.append("editable")
            if elem.get("scrollable"):
                parts.append("scrollable")
            if elem.get("checkable"):
                parts.append("checkable")
            
            bounds = elem.get("bounds", [0,0,0,0])
            if bounds != [0,0,0,0]:
                parts.append(f"bounds:{elem['bounds']}")
            
            tags = []
            if elem.get("clickable"): tags.append("👆")
            if elem.get("editable"): tags.append("✏️")
            if elem.get("scrollable"): tags.append("📜")
            if elem.get("checkable"): tags.append("☑️")
            tag_str = f" [{' '.join(tags)}]" if tags else ""
            
            lines.append(f"  {i+1}. {' | '.join(filter(None, parts))}{tag_str}")
        
        if len(elements) > 30:
            lines.append(f"  ... and {len(elements) - 30} more elements")
        
        return "\n".join(lines)

    def get_ui_summary(self, max_elements: int = 30) -> dict:
        """Get structured UI summary for LLM planner."""
        elements = self._get_interactive_elements()[:30]
        return {
            "package": self.get_current_package(),
            "activity": self.get_current_activity(),
            "screen_size": "720x1650",
            "elements": [
                {
                    "text": e.get("text", "")[:50],
                    "desc": e.get("desc", "")[:50],
                    "resource_id": e.get("resource_id", "")[:50],
                    "clickable": e.get("clickable", False),
                    "editable": e.get("editable", False),
                    "scrollable": e.get("scrollable", False),
                    "bounds": e.get("bounds", [0,0,0,0]),
                }
                for e in self._get_interactive_elements()[:30]
            ],
            "clickable_count": sum(1 for e in self._get_interactive_elements() if e.get("clickable")),
            "scrollable_count": sum(1 for e in self._get_interactive_elements() if e.get("scrollable")),
            "editable_count": sum(1 for e in self._get_interactive_elements() if e.get("editable")),
        }

    def get_ui_tree_for_llm(self, max_elements: int = 30) -> str:
        """Get compact UI tree string for LLM planner (text model)."""
        return self.get_ui_tree_for_llm(max_elements)

    # Vision fallback methods
    def capture_screenshot_base64(self) -> str:
        """Capture screenshot as base64 for vision model."""
        import base64
        png_bytes = self.device.screenshot()
        return base64.b64encode(png_bytes).decode('utf-8')

    def capture_screenshot_base64(self) -> str:
        """Capture screenshot as base64 for vision model."""
        import base64
        png_bytes = self.device.screenshot()
        return base64.b64encode(png_bytes).decode('utf-8')

    def capture_screenshot(self) -> bytes:
        """Capture screenshot as bytes."""
        png_bytes = self.device.screenshot()
        return png_bytes

    def get_vision_analysis(self, prompt: str = "Describe the current screen and identify interactive elements") -> str:
        """Get vision model analysis of current screen."""
        screenshot_b64 = self.capture_screenshot_base64()
        # This would call vision model - placeholder for now
        return f"[Vision analysis would be called with screenshot and prompt: {prompt}]"

    def find_element_smart(self, description: str, max_retries: int = 3) -> dict | None:
        """Smart element finder with hybrid approach."""
        # First try XML
        elements = self._get_interactive_elements()
        
        # Try exact text match
        for elem in self._get_interactive_elements():
            if elem.get("text", "").lower() == description.lower():
                return elem
            if elem.get("desc", "").lower() == description.lower():
                return elem
            if elem.get("resource_id", "").endswith(description.lower()):
                return elem
        
        # Try fuzzy match
        for elem in self._get_interactive_elements():
            text = (elem.get("text", "") + " " + elem.get("desc", "")).lower()
            if description.lower() in text:
                return elem
        
        return None

    def find_element_smart(self, description: str, max_retries: int = 3) -> dict | None:
        """Smart element finder with hybrid approach."""
        # First try XML
        elem = self.find_element_smart(description)
        if elem:
            return elem
        
        # Fallback to vision (would call vision model)
        # For now, return None - vision fallback would be implemented here
        return None

    def find_by_text(self, text: str, partial: bool = True) -> dict | None:
        """Find element by text (exact or partial)."""
        for elem in self._get_interactive_elements():
            elem_text = elem.get("text", "") or elem.get("desc", "")
            if partial:
                if text.lower() in elem_text.lower():
                    return elem
            else:
                if text == elem_text:
                    return elem
        return None

    def find_by_resource_id(self, resource_id: str) -> dict | None:
        """Find element by resource-id."""
        for elem in self._get_interactive_elements():
            if resource_id in elem.get("resource_id", ""):
                return elem
        return None

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def swipe(self, direction: str = "up", distance: float = 0.5) -> bool:
        """Swipe in direction."""
        if direction == "up":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "down":
            self.device.shell("input swipe 360 400 360 1200 300")
        elif direction == "left":
            self.device.shell("input swipe 600 800 100 800 300")
        elif direction == "right":
            self.device.shell("input swipe 100 800 500 800 300")
        return True

    def swipe(self, direction: str = "up", distance: float = 0.5) -> None:
        """Swipe page."""
        if direction == "up":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "down":
            self.device.shell("input swipe 360 400 360 1200 300")
        elif direction == "left":
            self.device.shell("input swipe 600 800 100 800 300")
        elif direction == "right":
            self.device.shell("input swipe 100 800 600 800 300")

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def swipe(self, direction: str = "up", distance: float = 0.5) -> None:
        """Swipe page."""
        mult = 1 if direction == "down" else -1
        self.device.shell(f"input swipe 360 1200 360 {int(1200 + mult * 400 * distance)} 300")

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self.device.shell(f"input tap {x} {y}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def get_ui_tree_for_llm(self, max_elements: int = 30) -> str:
        """Get compact UI tree string for LLM planner (text model)."""
        return self.get_ui_tree_for_llm(max_elements)

    def get_ui_summary(self, max_elements: int = 30) -> dict:
        """Get structured UI summary for LLM planner."""
        elements = self._get_interactive_elements()[:30]
        return {
            "package": self.get_current_package(),
            "activity": self.get_current_activity(),
            "screen_size": "720x1650",
            "elements": [
                {
                    "text": e.get("text", "")[:50],
                    "desc": e.get("desc", "")[:50],
                    "resource_id": e.get("resource_id", "")[:50],
                    "clickable": e.get("clickable", False),
                    "editable": e.get("editable", False),
                    "scrollable": e.get("scrollable", False),
                    "bounds": e.get("bounds", [0,0,0,0]),
                }
                for e in self._get_interactive_elements()[:30]
            ],
            "clickable_count": sum(1 for e in self._get_interactive_elements() if e.get("clickable")),
            "scrollable_count": sum(1 for e in self._get_interactive_elements() if e.get("scrollable")),
            "editable_count": sum(1 for e in self._get_interactive_elements() if e.get("editable")),
        }

    def get_ui_summary(self, max_elements: int = 30) -> dict:
        """Get UI summary for LLM planner."""
        return self.get_ui_summary(max_elements)

    def get_ui_tree_for_llm(self, max_elements: int = 30) -> str:
        """Get compact UI tree string for LLM planner (text model)."""
        return self.get_ui_tree_for_llm(max_elements)

    def capture_screenshot_base64(self) -> str:
        """Capture screenshot as base64 for vision model."""
        import base64
        png_bytes = self.device.screenshot()
        return base64.b64encode(png_bytes).decode('utf-8')

    def capture_screenshot_base64(self) -> str:
        """Capture screenshot as base64 for vision model."""
        import base64
        png_bytes = self.device.screenshot()
        return base64.b64encode(png_bytes).decode('utf-8')

    def capture_screenshot(self) -> bytes:
        """Capture screenshot as bytes."""
        return self.device.screenshot()

    def capture_screenshot_base64(self) -> str:
        """Capture screenshot as base64 for vision model."""
        import base64
        png_bytes = self.device.screenshot()
        return base64.b64encode(png_bytes).decode('utf-8')

    def get_vision_analysis(self, prompt: str = "Describe the current screen and identify interactive elements") -> str:
        """Get vision model analysis of current screen."""
        screenshot_b64 = self.capture_screenshot_base64()
        # This would call vision model - placeholder for now
        return f"[Vision analysis would be called with screenshot and prompt: {prompt}]"

    def find_element_smart(self, description: str, max_retries: int = 3) -> dict | None:
        """Smart element finder with hybrid approach."""
        # First try XML
        elem = self.find_element_smart(description)
        if elem:
            return elem
        # Fallback to vision (would call vision model)
        return None

    def find_element_smart(self, description: str, max_retries: int = 3) -> dict | None:
        """Smart element finder with hybrid approach."""
        # First try XML
        elem = self.find_element_smart(description)
        if elem:
            return elem
        
        # Fallback to vision (would call vision model)
        return None

    def find_by_text(self, text: str, partial: bool = True) -> dict | None:
        """Find element by text (exact or partial)."""
        for elem in self._get_interactive_elements():
            elem_text = elem.get("text", "") or elem.get("desc", "")
            if partial:
                if text.lower() in elem.lower():
                    return elem
            else:
                if text == elem_text:
                    return elem
        return None

    def find_by_resource_id(self, resource_id: str) -> dict | None:
        """Find element by resource-id."""
        for elem in self._get_interactive_elements():
            if resource_id in elem.get("resource_id", ""):
                return elem
        return None

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self.device.shell(f"input tap {x} {y}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def scroll(self, direction: str = "up", distance: float = 0.5) -> None:
        """Scroll page."""
        if direction == "up":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "down":
            self.device.shell("input swipe 360 400 360 1200 300")
        elif direction == "left":
            self.device.shell("input swipe 600 800 100 800 300")
        elif direction == "right":
            self.device.shell("input swipe 100 800 600 800 300")

    def swipe(self, direction: str = "up", distance: float = 0.5) -> None:
        """Swipe page."""
        mult = 1 if direction == "down" else -1
        self.device.shell(f"input swipe 360 1200 360 {int(1200 + mult * 400 * distance)} 300")

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self.device.shell(f"input tap {x} {y}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def get_ui_tree_for_llm(self, max_elements: int = 30) -> str:
        """Get compact UI tree string for LLM planner (text model)."""
        return self.get_ui_tree_for_llm(max_elements)

    def get_ui_summary(self, max_elements: int = 30) -> dict:
        """Get structured UI summary for LLM planner."""
        return self.get_ui_summary(max_elements)

    def get_ui_tree_for_llm(self, max_elements: int = 30) -> str:
        """Get compact UI tree string for LLM planner (text model)."""
        return self.get_ui_tree_for_llm(max_elements)

    def get_ui_summary(self, max_elements: int = 30) -> dict:
        """Get structured UI summary for LLM planner."""
        return self.get_ui_summary(max_elements)

    def get_current_package(self) -> str:
        return self.device.app_current().get("package", "")

    def get_current_activity(self) -> str:
        return self.device.app_current().get("activity", "")

    def get_current_package(self) -> str:
        return self.device.app_current().get("package", "")

    def get_current_activity(self) -> str:
        return self.device.app_current().get("activity", "")

    def get_current_activity(self) -> str:
        return self.device.app_current().get("activity", "")

    def get_current_package(self) -> str:
        return self.device.app_current().get("package", "")

    def find_element_smart(self, description: str, max_retries: int = 3) -> dict | None:
        """Smart element finder with hybrid approach."""
        # First try XML
        for elem in self._get_interactive_elements():
            if elem.get("text", "").lower() == description.lower():
                return elem
            if elem.get("desc", "").lower() == description.lower():
                return elem
            if description.lower() in elem.get("text", "").lower():
                return elem
            if description.lower() in elem.get("desc", "").lower():
                return elem
        
        # Try fuzzy match
        for elem in self._get_interactive_elements():
            text = (elem.get("text", "") + " " + elem.get("desc", "")).lower()
            if description.lower() in text:
                return elem
        
        return None

    def find_element_smart(self, description: str, max_retries: int = 3) -> dict | None:
        """Smart element finder with hybrid approach."""
        return self.find_element_smart(description, max_retries)

    def find_by_text(self, text: str, partial: bool = True) -> dict | None:
        """Find element by text (exact or partial)."""
        for elem in self._get_interactive_elements():
            elem_text = elem.get("text", "") or elem.get("desc", "")
            if partial:
                if text.lower() in elem_text.lower():
                    return elem
            else:
                if text == elem_text:
                    return elem
        return None

    def find_by_resource_id(self, resource_id: str) -> dict | None:
        """Find element by resource-id."""
        for elem in self._get_interactive_elements():
            if resource_id in elem.get("resource_id", ""):
                return elem
        return None

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self.device.shell(f"input tap {x} {y}")

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self.device.shell(f"input tap {x} {y}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def scroll(self, direction: str = "down", distance: float = 0.5) -> None:
        """Scroll page."""
        if direction == "down":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "up":
            self.device.shell("input swipe 360 400 360 1200 300")

    def scroll(self, direction: str = "down", distance: float = 0.5) -> None:
        """Scroll page."""
        if direction == "down":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "up":
            self.device.shell("input swipe 360 400 360 1200 300")

    def swipe(self, direction: str = "up", distance: float = 0.5) -> None:
        """Swipe page."""
        if direction == "up":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "down":
            self.device.shell("input swipe 360 400 360 1200 300")
        elif direction == "left":
            self.device.shell("input swipe 600 800 100 800 300")
        elif direction == "right":
            self.device.shell("input swipe 100 800 600 800 300")

    def swipe(self, direction: str = "up", distance: float = 0.5) -> None:
        """Swipe page."""
        if direction == "up":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "down":
            self.device.shell("input swipe 360 400 360 1200 300")

    def scroll(self, direction: str = "down", distance: float = 0.5) -> None:
        """Scroll page."""
        if direction == "down":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "up":
            self.device.shell("input swipe 360 400 360 1200 300")

    def swipe(self, direction: str = "up", distance: float = 0.5) -> None:
        """Swipe page."""
        if direction == "up":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "down":
            self.device.shell("input swipe 360 400 360 1200 300")

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self.device.shell(f"input tap {x} {y}")

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self.device.shell(f"input tap {x} {y}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def find_element_smart(self, description: str, max_retries: int = 3) -> dict | None:
        """Smart element finder with hybrid approach."""
        return self.find_element_smart(description)

    def find_element_smart(self, description: str, max_retries: int = 3) -> dict | None:
        """Smart element finder with hybrid approach."""
        # First try XML
        for elem in self._get_interactive_elements():
            if elem.get("text", "").lower() == description.lower():
                return elem
            if elem.get("desc", "").lower() == description.lower():
                return elem
            if description.lower() in elem.get("text", "").lower():
                return elem
            if description.lower() in elem.get("desc", "").lower():
                return elem
        
        # Try fuzzy match
        for elem in self._get_interactive_elements():
            text = (elem.get("text", "") + " " + elem.get("desc", "")).lower()
            if description.lower() in text:
                return elem
        
        return None

    def find_element_smart(self, description: str, max_retries: int = 3) -> dict | None:
        """Smart element finder with hybrid approach."""
        # First try XML
        for elem in self._get_interactive_elements():
            if elem.get("text", "").lower() == description.lower():
                return elem
            if elem.get("desc", "").lower() == description.lower():
                return elem
            if description.lower() in elem.get("text", "").lower():
                return elem
            if description.lower() in elem.get("desc", "").lower():
                return elem
        
        # Try fuzzy match
        for elem in self._get_interactive_elements():
            text = (elem.get("text", "") + " " + elem.get("desc", "")).lower()
            if description.lower() in text:
                return elem
        
        return None

    def find_by_text(self, text: str, partial: bool = True) -> dict | None:
        """Find element by text (exact or partial)."""
        for elem in self._get_interactive_elements():
            elem_text = elem.get("text", "") or elem.get("desc", "")
            if partial:
                if text.lower() in elem_text.lower():
                    return elem
            else:
                if text == elem_text:
                    return elem
        return None

    def find_by_resource_id(self, resource_id: str) -> dict | None:
        """Find element by resource-id."""
        for elem in self._get_interactive_elements():
            if resource_id in elem.get("resource_id", ""):
                return elem
        return None

    def find_by_resource_id(self, resource_id: str) -> dict | None:
        """Find element by resource-id."""
        for elem in self._get_interactive_elements():
            if resource_id in elem.get("resource_id", ""):
                return elem
        return None

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self.device.shell(f"input tap {x} {y}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def scroll(self, direction: str = "down", distance: float = 0.5) -> None:
        """Scroll page."""
        if direction == "down":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "up":
            self.device.shell("input swipe 360 400 360 1200 300")

    def swipe(self, direction: str = "up", distance: float = 0.5) -> None:
        """Swipe page."""
        if direction == "up":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "down":
            self.device.shell("input swipe 360 400 360 1200 300")
        elif direction == "left":
            self.device.shell("input swipe 600 800 100 800 300")
        elif direction == "right":
            self.device.shell("input swipe 100 800 600 800 300")

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self.device.shell(f"input tap {x} {y}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def type_text(self, text: str) -> None:
        """Type text into focused field."""
        escaped = text.replace(' ', '%s')
        self.device.shell(f"input text {escaped}")

    def click_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self.device.shell(f"input tap {x} {y}")

    def scroll(self, direction: str = "down", distance: float = 0.5) -> None:
        """Scroll page."""
        if direction == "down":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "up":
            self.device.shell("input swipe 360 400 360 1200 300")

    def swipe(self, direction: str = "up", distance: float = 0.5) -> None:
        """Swipe page."""
        if direction == "up":
            self.device.shell("input swipe 360 1200 360 400 300")
        elif direction == "down":
            self.device.shell("input swipe 360 400 360 1200 300")
        elif direction == "left":
            self.device.shell("input swipe 600 800 100 800 300")
        elif direction == "right":
            self.device.shell("input swipe 100 800 600 800 300")

    def terminate_element(self, element: dict) -> bool:
        """Click element by bounds center."""
        bounds = element.get("bounds", [0,0,0,0])
        if bounds != [0,0,0,0]:
            x = (bounds[0] + bounds[2]) // 2
            y = (bounds[1] + bounds[3]) // 2
            self.device.shell(f"input tap {x} {y}")
            return True
        return False
