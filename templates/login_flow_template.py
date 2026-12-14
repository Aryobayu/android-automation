"""
Auto test: Login → Verify Dashboard → Screenshot
Customize SELECTORS dict for your real app.
"""
import pytest
from modules.adb_client import ADBClient
from modules.actions import Actions


# ===== CUSTOMIZE THESE FOR YOUR REAL APP =====
# Use uiautomator2 selector syntax directly (not strings)
SELECTORS = {
    "username_field": lambda d: d(resourceId="com.example.app:id/et_username"),
    "password_field": lambda d: d(resourceId="com.example.app:id/et_password"),
    "login_button":   lambda d: d(resourceId="com.example.app:id/btn_login"),
    # Dashboard verification - pick ONE that exists in your app:
    "dashboard":      lambda d: d(resourceId="com.example.app:id/dashboard"),
}
CREDENTIALS = {"username": "testuser", "password": "testpass123"}
# ==============================================


@pytest.fixture(scope="session")
def client():
    c = ADBClient()
    c.connect()
    yield c


@pytest.fixture
def actions(client):
    return Actions(client)


def test_01_app_start(actions):
    """Launch target app."""
    pkg = actions.client.cfg["app"]["package"]
    act = actions.client.cfg["app"]["activity"]
    actions.app_stop(pkg)
    actions.app_start(pkg, act)
    # Wait for login screen - adjust selector as needed
    actions.wait_exists(lambda d: d(text="Login"), timeout=10)
    actions.client.screenshot("01_app_launched")


def test_02_login_flow(actions):
    """Enter credentials & tap login."""
    d = actions.d
    
    # Input username
    username_el = SELECTORS["username_field"](d)
    username_el.clear_text()
    username_el.set_text(CREDENTIALS["username"])
    
    # Input password
    pwd_el = SELECTORS["password_field"](d)
    pwd_el.clear_text()
    pwd_el.set_text(CREDENTIALS["password"])
    
    actions.client.screenshot("02_credentials_entered")
    
    # Tap login
    SELECTORS["login_button"](d).click()
    
    # Wait for dashboard
    assert actions.wait_exists(SELECTORS["dashboard"], timeout=15), "Dashboard not found after login"
    actions.client.screenshot("03_dashboard_loaded")


def test_03_verify_dashboard_elements(actions):
    """Verify key dashboard elements exist (customize as needed)."""
    actions.client.screenshot("04_dashboard_verified")


def test_04_logout_cleanup(actions):
    """Optional: logout & stop app."""
    pkg = actions.client.cfg["app"]["package"]
    # actions.click(desc="Logout")  # if logout button exists
    actions.app_stop(pkg)
    actions.client.screenshot("05_app_stopped")
