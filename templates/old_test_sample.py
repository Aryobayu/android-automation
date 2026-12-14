import pytest
from modules.adb_client import ADBClient
from modules.actions import Actions


@pytest.fixture(scope="session")
def client():
    c = ADBClient()
    c.connect()
    yield c


@pytest.fixture
def actions(client):
    return Actions(client)


def test_device_connected(actions):
    """Sanity: device reachable & uiautomator2 running"""
    info = actions.d.device_info
    assert info["screenOn"] is True
    assert "model" in info
    print(f"Device: {info['model']}, Android: {info['version']}")


def test_home_screen(actions):
    """Contoh: cek launcher ada di home (ganti selector sesuai device)"""
    # Contoh: resourceId="com.miui.home:id/icon" atau text="Settings"
    # actions.wait_exists(text="Settings", timeout=5)
    # actions.screenshot("home_screen")
    pytest.skip("Adjust selector to match your launcher")


def test_open_settings(actions):
    """Contoh: buka Settings via text"""
    # actions.click(text="Settings")
    # actions.wait_exists(resourceId="com.android.settings:id/dashboard", timeout=5)
    # actions.screenshot("settings_opened")
    # actions.d.press("back")
    pytest.skip("Adjust selector to match your device")
