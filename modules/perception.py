"""Perception: ubah UI hierarchy XML menjadi elemen yang bisa dipakai agent."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable

import uiautomator2 as u2


class DeviceError(RuntimeError):
    """Device tidak bisa dihubungi atau perintah ditolak."""


BOUNDS_RE = re.compile(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")


@dataclass
class UIElement:
    text: str = ""
    desc: str = ""
    resource_id: str = ""
    cls: str = ""
    package: str = ""
    bounds: tuple[int, int, int, int] = (0, 0, 0, 0)
    clickable: bool = False
    scrollable: bool = False
    enabled: bool = True
    focused: bool = False
    editable: bool = False
    password: bool = False

    @property
    def label(self) -> str:
        return self.text or self.desc or self.resource_id.rsplit("/", 1)[-1]

    @property
    def center(self) -> tuple[int, int]:
        x1, y1, x2, y2 = self.bounds
        return ((x1 + x2) // 2, (y1 + y2) // 2)

    def as_dict(self) -> dict:
        data = asdict(self)
        data["label"] = self.label
        data["center"] = self.center
        return data


def _bounds(value: str | None) -> tuple[int, int, int, int]:
    match = BOUNDS_RE.search(value or "")
    if not match:
        return (0, 0, 0, 0)
    return tuple(int(x) for x in match.groups())  # type: ignore[return-value]


def _flag(node: ET.Element, name: str) -> bool:
    return node.get(name) == "true"


class Perception:
    def __init__(self, device: u2.Device):
        self.d = device

    def elements(self, include_systemui: bool = True) -> list[UIElement]:
        xml = self.d.dump_hierarchy()
        root = ET.fromstring(xml)
        result: list[UIElement] = []
        for node in root.iter("node"):
            package = node.get("package") or ""
            if not include_systemui and package == "com.android.systemui":
                continue
            element = UIElement(
                text=node.get("text") or "",
                desc=node.get("content-desc") or "",
                resource_id=node.get("resource-id") or "",
                cls=node.get("class") or "",
                package=package,
                bounds=_bounds(node.get("bounds")),
                clickable=_flag(node, "clickable"),
                scrollable=_flag(node, "scrollable"),
                enabled=_flag(node, "enabled"),
                focused=_flag(node, "focused"),
                editable=_flag(node, "editable"),
                password=_flag(node, "password"),
            )
            if not (
                element.text
                or element.desc
                or element.clickable
                or element.editable
                or element.scrollable
            ):
                continue
            result.append(element)
        return result

    def find(
        self,
        *,
        text: str | None = None,
        contains: str | None = None,
        resource_id: str | None = None,
        desc: str | None = None,
        cls: str | None = None,
        clickable: bool | None = None,
    ) -> UIElement | None:
        for element in self.elements():
            if text is not None and element.text != text:
                continue
            if contains is not None:
                haystack = f"{element.text} {element.desc}".lower()
                if contains.lower() not in haystack:
                    continue
            if resource_id is not None and resource_id not in element.resource_id:
                continue
            if desc is not None and desc.lower() not in element.desc.lower():
                continue
            if cls is not None and cls not in element.cls:
                continue
            if clickable is not None and element.clickable != clickable:
                continue
            return element
        return None

    def find_all(
        self,
        *,
        contains: str | None = None,
        resource_id: str | None = None,
        cls: str | None = None,
    ) -> list[UIElement]:
        result = []
        for element in self.elements():
            if contains is not None:
                haystack = f"{element.text} {element.desc}".lower()
                if contains.lower() not in haystack:
                    continue
            if resource_id is not None and resource_id not in element.resource_id:
                continue
            if cls is not None and cls not in element.cls:
                continue
            result.append(element)
        return result

    def exists_text(self, text: str) -> bool:
        return any(e.text == text or e.desc == text for e in self.elements())

    def exists_contains(self, needle: str) -> bool:
        needle = needle.lower()
        return any(
            needle in f"{e.text} {e.desc}".lower() for e in self.elements()
        )

    def visible_texts(self, limit: int = 80) -> list[str]:
        texts: list[str] = []
        for element in self.elements(include_systemui=False):
            label = element.text.strip() or element.desc.strip()
            if label and label not in texts:
                texts.append(label)
            if len(texts) >= limit:
                break
        return texts

    def screenshot(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.d.screenshot(str(path))
        return path

    def describe(self) -> dict:
        elements = self.elements()
        app = self.d.app_current()
        width, height = self.d.window_size()
        return {
            "package": app.get("package", ""),
            "activity": app.get("activity", ""),
            "screen": [width, height],
            "element_count": len(elements),
            "clickable_count": sum(1 for e in elements if e.clickable),
            "texts": self.visible_texts(30),
        }

    # Hybrid perception integration
    def get_hybrid_perception(self):
        """Get hybrid perception engine for advanced UI analysis."""
        from modules.perception_hybrid import HybridPerception
        return HybridPerception(self.d, {})


# Backward compatibility
def _bounds(value: str | None) -> tuple[int, int, int, int]:
    match = re.search(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", value or "")
    if not match:
        return (0, 0, 0, 0)
    return tuple(int(x) for x in match.groups())


def _flag(node: ET.Element, name: str) -> bool:
    return node.get(name) == "true"


BATTERY_STATUS = {
    1: "unknown",
    2: "charging",
    3: "discharging",
    4: "not_charging",
    5: "full",
}
