"""Thin wrapper around uiautomator2 connection."""
import yaml
from pathlib import Path
import uiautomator2 as u2


class ADBClient:
    def __init__(self, config_path="config.yaml"):
        with open(config_path, "r", encoding="utf-8") as f:
            self.cfg = yaml.safe_load(f)
        self._device: u2.Device | None = None

    def connect(self) -> u2.Device:
        serial = self.cfg["device"]["serial"]
        timeout = self.cfg["device"]["timeout"]
        self._device = u2.connect(serial)
        self._device.implicitly_wait(timeout)
        return self._device

    def get_device(self) -> u2.Device:
        if self._device is None:
            self.connect()
        return self._device

    def screenshot(self, name: str) -> str:
        path = Path(self.cfg["paths"]["screenshots"]) / f"{name}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        self._device.screenshot(str(path))
        return str(path)
