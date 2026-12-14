"""Live device tests — benar-benar mengeksekusi HP via wireless ADB.

Jalankan: ./venv/bin/python -m pytest tests/test_live_device.py -v
"""
from __future__ import annotations

import time
from pathlib import Path

import pytest
import uiautomator2 as u2
import yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
SERIAL = CFG["device"]["serial"]


@pytest.fixture(scope="session")
def d():
    try:
        device = u2.connect(SERIAL)
        _ = device.info
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Device {SERIAL} tidak terhubung: {exc}")
    yield device
    try:
        device.press("home")
    except Exception:  # noqa: BLE001
        pass


def test_01_connection_and_info(d):
    info = d.info
    assert info.get("displayWidth", 0) > 0
    assert info.get("displayHeight", 0) > 0
    assert info.get("sdkInt", 0) >= 30


def test_02_screenshot(d, tmp_path):
    target = tmp_path / "device.png"
    d.screenshot(str(target))
    assert target.exists()
    assert target.stat().st_size > 10_000


def test_03_ui_hierarchy(d):
    xml = d.dump_hierarchy()
    assert "<hierarchy" in xml
    assert len(xml) > 500


def test_04_open_settings(d):
    d.app_stop("com.android.settings")
    d.app_start("com.android.settings", ".Settings")
    time.sleep(2)
    assert d.app_current()["package"] == "com.android.settings"
    assert d(text="Setelan").exists or d(text="Settings").exists
    d.press("home")


def test_05_calculator_7x8(d):
    d.app_stop("com.miui.calculator")
    d.app_start("com.miui.calculator", ".cal.CalculatorActivity")
    time.sleep(1.5)
    assert d.app_current()["package"] == "com.miui.calculator"

    d(text="7").click()
    d(description="perkalian").click()
    d(text="8").click()
    d(description="sama dengan").click()
    time.sleep(0.6)

    result = d(resourceId="com.miui.calculator:id/result").get_text()
    assert "56" in result, f"hasil tidak sesuai: {result!r}"
    d.press("home")


def _device():
    from modules.config import load_config
    from modules.device import Device

    return Device(load_config(ROOT / "config.yaml"))


def test_06_browser_cdp(tmp_path):
    from modules.browser import ChromeBrowser

    device = _device()
    browser = ChromeBrowser(device, device.cfg)
    try:
        meta = browser.navigate("https://example.com")
        text = browser.text(1000)
        assert "example" in f"{meta['title']} {text}".lower()
        assert not meta["challenge"]
        target = tmp_path / "browser.png"
        browser.screenshot(target)
        assert target.stat().st_size > 5_000
    finally:
        browser.close()


def test_07_termux_executes_on_device():
    from modules.termux import TermuxRunner

    device = _device()
    result = TermuxRunner(device, device.cfg).run("echo live-termux && uname -s")
    assert result["status"] == 0
    assert "live-termux" in result["output"]
    assert "Linux" in result["output"]


def test_08_unzip_on_device(tmp_path):
    from modules.files import DeviceFiles, create_zip

    device = _device()
    archive = create_zip({"live.txt": "halo-live-device"}, tmp_path / "live.zip")
    files = DeviceFiles(device, device.cfg)
    result = files.extract(archive, engine="auto")
    content = files.read_text(f"{result['dest']}/live.txt")
    assert "halo-live-device" in content
