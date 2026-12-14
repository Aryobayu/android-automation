"""High-level UI actions dengan safety policy."""
from __future__ import annotations

import time
from typing import Callable

from modules.device import Device, DeviceError
from modules.perception import Perception, UIElement
from modules.safety import SafetyPolicy


class Actions:
    def __init__(self, device: Device, perception: Perception | None = None):
        self.device = device
        self.d = device.d
        self.perception = perception or Perception(self.d)
        self.safety = SafetyPolicy(device.cfg)

    # ------------------------------------------------------------------ tapping
    def tap_xy(self, x: int, y: int) -> None:
        self.d.click(x, y)

    def tap_element(self, element: UIElement) -> None:
        self.safety.assert_text(element.label)
        self.d.click(*element.center)

    def tap_text(self, text: str, timeout: float = 8, contains: bool = False) -> None:
        self.safety.assert_text(text)
        selector = self.d(textContains=text) if contains else self.d(text=text)
        selector.click(timeout=timeout)

    def tap_desc(self, desc: str, timeout: float = 8) -> None:
        self.safety.assert_text(desc)
        self.d(description=desc).click(timeout=timeout)

    def tap_id(self, resource_id: str, timeout: float = 8) -> None:
        self.d(resourceId=resource_id).click(timeout=timeout)

    def long_press(self, element: UIElement, duration: float = 1.0) -> None:
        self.d.long_click(*element.center, duration)

    # ------------------------------------------------------------------- typing
    def type_text(self, text: str, element: UIElement | None = None, clear: bool = True) -> None:
        self.safety.assert_text(text)
        if element is not None:
            self.safety.assert_text(element.label)
            self.d.click(*element.center)
        self.d.send_keys(text, clear=clear)

    # ------------------------------------------------------------------ gestures
    def swipe(self, direction: str = "up", scale: float = 0.7, duration: float = 0.25) -> None:
        self.d.swipe_ext(direction, scale=scale, duration=duration)

    def scroll(self, direction: str = "up", steps: int = 1) -> None:
        for _ in range(max(1, steps)):
            self.swipe(direction)
            time.sleep(0.35)

    def press(self, key: str = "back") -> None:
        self.d.press(key)

    # -------------------------------------------------------------------- waits
    def wait_text(self, text: str, timeout: float = 8, contains: bool = False) -> bool:
        selector = self.d(textContains=text) if contains else self.d(text=text)
        return bool(selector.wait(timeout=timeout))

    def wait_gone(self, text: str, timeout: float = 8) -> bool:
        return bool(self.d(text=text).wait_gone(timeout=timeout))

    def wait_id(self, resource_id: str, timeout: float = 8) -> bool:
        return bool(self.d(resourceId=resource_id).wait(timeout=timeout))

    def exists_text(self, text: str) -> bool:
        return bool(self.d(text=text).exists)

    def exists_id(self, resource_id: str) -> bool:
        return bool(self.d(resourceId=resource_id).exists)

    # ------------------------------------------------------------------ apps
    def open_app(self, package: str, activity: str | None = None) -> None:
        self.safety.assert_package(package)
        self.device.open_app(package, activity)

    def stop_app(self, package: str) -> None:
        self.safety.assert_package(package)
        self.device.stop_app(package)

    def current_app(self) -> dict[str, str]:
        return self.device.current_app()

    # ------------------------------------------------------------------ helpers
    def element_info(self, resource_id: str) -> dict:
        info = self.d(resourceId=resource_id).info
        return info or {}

    def get_text(self, resource_id: str) -> str:
        info = self.element_info(resource_id)
        return info.get("text") or info.get("contentDescription") or ""

    def screenshot(self, path: str) -> str:
        self.device.screenshot(path)
        return path
