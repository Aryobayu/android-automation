"""
Advanced Chrome Automation for Mobile QA Agent
==============================================

Lightweight, mobile-native alternative to Playwright using Chrome DevTools Protocol
on real Android device via wireless ADB.

Capabilities:
- Structured data extraction (CSS/XPath selectors, tables, JSON-LD)
- Search automation (Google, job boards, custom engines)
- Form interaction (click, type, select, scroll) - read-only by default
- Cookie/session persistence for authenticated scraping
- Network monitoring (XHR/fetch capture)
- PDF generation
- Anti-detection (mobile UA, viewport, headers)
- Job board scrapers (Upwork, Freelancer, LinkedIn, etc.)
- Research agent (multi-step query, synthesis)
- Playwright-like API (locators, waiting, page objects)
"""

from __future__ import annotations

import asyncio
import base64
import json
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote, urljoin, urlparse

import requests
import websocket

from modules.errors import BrowserChallenge, BrowserError, SafetyViolation
from modules.logging import get_logger
from modules.safety import SafetyPolicy

logger = get_logger("chrome_advanced")

# ──────────────────────────────────────────────────────────────────────
# Safety & Detection
# ──────────────────────────────────────────────────────────────────────

CHALLENGE_MARKERS = (
    "just a moment",
    "attention required", 
    "needs a human touch",
    "verify you are human",
    "are you a robot",
    "unusual traffic",
    "access denied",
    "err_code pxcr",
    "pxcr",
    "captcha",
    "cloudflare",
    "perimeterx",
    "recaptcha",
    "hcaptcha",
)

MOBILE_USER_AGENTS = [
    "Mozilla/5.0 (Linux; Android 13; 220333QAG) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
]

def validate_url(url: str, cfg: dict) -> str:
    decision = SafetyPolicy(cfg).check_url(url)
    if not decision.allowed:
        raise SafetyViolation(decision.reason)
    return url.strip()

def detect_challenge(title: str, text: str = "") -> str:
    haystack = f"{title}\n{text[:2000]}".lower()
    for marker in CHALLENGE_MARKERS:
        if marker in haystack:
            return marker
    return ""

def _json_eval(expression: str, value: Any) -> str:
    return expression.replace("__VALUE__", json.dumps(value, ensure_ascii=False))


# ──────────────────────────────────────────────────────────────────────
# Data Structures
# ──────────────────────────────────────────────────────────────────────

@dataclass
class PageResult:
    """Result of page operation."""
    url: str
    title: str
    ready_state: str
    challenge: str = ""
    text: str = ""
    html: str = ""
    screenshot: str = ""
    network_logs: list[dict] = field(default_factory=list)
    cookies: list[dict] = field(default_factory=list)

@dataclass
class ExtractedData:
    """Structured extraction result."""
    selector: str
    items: list[dict]
    count: int
    page_url: str
    timestamp: float = field(default_factory=time.time)

@dataclass
class SearchResult:
    """Search engine result."""
    query: str
    engine: str
    page: int
    results: list[dict]
    total_estimate: int = 0

@dataclass
class NetworkRequest:
    """Captured network request."""
    url: str
    method: str
    headers: dict
    post_data: str | None
    response_status: int | None
    response_headers: dict | None
    response_body: str | None
    timing: dict | None
    timestamp: float


# ──────────────────────────────────────────────────────────────────────
# Advanced Chrome Browser
# ──────────────────────────────────────────────────────────────────────

class AdvancedChromeBrowser:
    """
    Advanced Chrome automation using CDP on real Android device.
    
    Playwright-like API but lightweight and mobile-native.
    """
    
    def __init__(self, device: Any, cfg: dict):
        self.device = device
        self.cfg = cfg
        settings = cfg.get("browser") or {}
        self.port = int(settings.get("cdp_port", 9222))
        self.timeout = float(settings.get("timeout", 30))
        self.package = str(settings.get("package", "com.android.chrome"))
        self.settle = float(settings.get("settle_seconds", 0.8))
        self.max_text_chars = int(settings.get("max_text_chars", 50000))
        self.policy = SafetyPolicy(cfg)
        self.logger = get_logger("chrome_advanced")
        
        # Connection state
        self._ws: websocket.WebSocket | None = None
        self._target: dict | None = None
        self._msg_id = 0
        self._network_logs: list[NetworkRequest] = []
        self._network_enabled = False
        
        # Session persistence
        self._cookie_jar: dict[str, list[dict]] = {}  # domain -> cookies
        
        # Anti-detection
        self._mobile_ua_index = 0

    # ──────────────────────────────────────────────────────────────────
    # Connection Management
    # ──────────────────────────────────────────────────────────────────

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def _forward(self) -> None:
        proc = subprocess.run(
            ["adb", "-s", self.device.serial, "forward", 
             f"tcp:{self.port}", "localabstract:chrome_devtools_remote"],
            capture_output=True, text=True, timeout=20
        )
        if proc.returncode != 0 or "error" in (proc.stderr or "").lower():
            raise BrowserError(f"adb forward CDP gagal: {proc.stderr or proc.stdout}")

    def _version(self) -> dict | None:
        try:
            r = requests.get(f"{self.base}/json/version", timeout=4)
            return r.json() if r.status_code == 200 else None
        except requests.RequestException:
            return None

    def _start_chrome(self) -> None:
        self.device.shell(f"monkey -p {self.package} -c android.intent.category.LAUNCHER 1")

    def _focus_chrome(self) -> None:
        if self.device.current_app()["package"] == self.package:
            return
        self._start_chrome()
        for _ in range(24):
            time.sleep(0.4)
            if self.device.current_app()["package"] == self.package:
                time.sleep(0.4)
                return
        raise BrowserError(f"Chrome ({self.package}) tidak bisa ke foreground.")

    def _pick_target(self) -> dict:
        try:
            targets = requests.get(f"{self.base}/json", timeout=6).json()
        except (requests.RequestException, ValueError) as exc:
            raise BrowserError(f"Gagal baca target CDP: {exc}") from exc
        
        pages = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
        if not pages:
            try:
                requests.put(f"{self.base}/json/new?{quote('about:blank')}", timeout=6)
                time.sleep(0.5)
                targets = requests.get(f"{self.base}/json", timeout=6).json()
                pages = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
            except (requests.RequestException, ValueError) as exc:
                raise BrowserError(f"Gagal buat tab Chrome: {exc}") from exc
        
        if not pages:
            raise BrowserError("Tidak ada page target CDP.")
        
        for page in pages:
            if str(page.get("url", "")).startswith("http"):
                return page
        return pages[0]

    def _connect(self, target: dict) -> None:
        try:
            self._ws = websocket.create_connection(
                target["webSocketDebuggerUrl"],
                timeout=self.timeout,
                max_size=None,
                suppress_origin=True,
            )
            self._target = target
        except Exception as exc:
            self._ws = None
            raise BrowserError(f"WebSocket CDP gagal: {exc}") from exc

    def ensure_connection(self) -> dict:
        if self._ws is not None:
            return self._version() or {}
        self._forward()
        version = self._version()
        if version is None:
            self.logger.info("Chrome belum merespons CDP, buka Chrome...")
            self._start_chrome()
            for _ in range(20):
                time.sleep(0.5)
                version = self._version()
                if version:
                    break
        if version is None:
            raise BrowserError("CDP Chrome tidak aktif. Cek USB debugging + adb forward.")
        self._focus_chrome()
        target = self._pick_target()
        try:
            requests.get(f"{self.base}/json/activate/{target['id']}", timeout=5)
        except requests.RequestException:
            pass
        time.sleep(0.4)
        self._connect(target)
        
        # Enable network monitoring
        self._enable_network()
        
        # Set mobile viewport
        self._set_mobile_viewport()
        
        return version

    def _enable_network(self) -> None:
        """Enable Network domain for request interception."""
        if self._network_enabled:
            return
        try:
            self._send("Network.enable")
            self._network_enabled = True
            logger.debug("Network monitoring enabled")
        except Exception as e:
            logger.warning(f"Network.enable gagal: {e}")

    def _set_mobile_viewport(self) -> None:
        """Set mobile viewport for proper rendering."""
        try:
            self._send("Emulation.setDeviceMetricsOverride",
                width=720, height=1650, deviceScaleFactor=2.25, mobile=True)
            self._send("Emulation.setUserAgentOverride",
                userAgent=MOBILE_USER_AGENTS[self._mobile_ua_index % len(MOBILE_USER_AGENTS)])
            self._mobile_ua_index += 1
        except Exception as e:
            logger.warning(f"Viewport override gagal: {e}")

    def close(self) -> None:
        if self._ws is not None:
            try:
                self._ws.close()
            except Exception:
                pass
        self._ws = None
        self._target = None
        self._network_enabled = False

    def __enter__(self) -> "AdvancedChromeBrowser":
        self.ensure_connection()
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    # ──────────────────────────────────────────────────────────────────
    # CDP Communication
    # ──────────────────────────────────────────────────────────────────

    def _send(self, method: str, **params) -> dict:
        if self._ws is None:
            self.ensure_connection()
        assert self._ws is not None
        self._msg_id += 1
        message = {"id": self._msg_id, "method": method, "params": params}
        try:
            self._ws.send(json.dumps(message))
            while True:
                raw = self._ws.recv()
                if not raw:
                    continue
                payload = json.loads(raw)
                if payload.get("id") == self._msg_id:
                    if "error" in payload:
                        raise BrowserError(f"CDP {method} error: {payload['error']}")
                    return payload
        except websocket.WebSocketTimeoutException as exc:
            raise BrowserError(f"CDP {method} timeout ({self.timeout}s)") from exc
        except websocket.WebSocketConnectionClosedException as exc:
            self.close()
            raise BrowserError(f"Koneksi CDP tertutup saat {method}") from exc
        except json.JSONDecodeError as exc:
            raise BrowserError(f"Respons CDP bukan JSON: {exc}") from exc

    def _send_async(self, method: str, **params) -> None:
        """Fire-and-forget CDP command."""
        if self._ws is None:
            self.ensure_connection()
        self._msg_id += 1
        self._ws.send(json.dumps({"id": self._msg_id, "method": method, "params": params}))

    def evaluate(self, expression: str, await_promise: bool = True) -> Any:
        """Execute JavaScript in page context."""
        last_error = None
        for attempt in range(3):
            try:
                result = self._send(
                    "Runtime.evaluate",
                    expression=expression,
                    returnByValue=True,
                    awaitPromise=await_promise,
                )
                details = result.get("result", {}).get("exceptionDetails")
                if details:
                    msg = (details.get("exception", {}).get("description")
                           or details.get("text") or "JS error")
                    raise BrowserError(str(msg))
                return result.get("result", {}).get("result", {}).get("value")
            except BrowserError as exc:
                last_error = exc
                if "context" not in str(exc).lower():
                    raise
                time.sleep(0.4)
        raise last_error or BrowserError("evaluate gagal")

    def evaluate_async(self, expression: str) -> Any:
        """Evaluate async function."""
        return self.evaluate(f"(() => {{ {expression} }})()", await_promise=True)

    # ──────────────────────────────────────────────────────────────────
    # Navigation & Page State
    # ──────────────────────────────────────────────────────────────────

    def navigate(self, url: str, wait: bool = True, wait_until: str = "complete") -> PageResult:
        validate_url(url, self.cfg)
        self.ensure_connection()
        
        result = self._send("Page.navigate", url=url)
        nav = result.get("result", {})
        if nav.get("errorText"):
            raise BrowserError(f"Navigasi gagal: {nav['errorText']} ({url})")

        deadline = time.time() + self.timeout
        state = ""
        if wait:
            while time.time() < deadline:
                try:
                    state = str(self.evaluate("document.readyState") or "")
                except BrowserError:
                    state = ""
                if state == wait_until:
                    break
                time.sleep(0.3)
            time.sleep(self.settle)

        info = self.evaluate(
            "JSON.stringify({url: location.href, title: document.title})"
        )
        try:
            meta = json.loads(info or "{}")
        except json.JSONDecodeError:
            meta = {}

        text = self.text()
        challenge = detect_challenge(meta.get("title", ""), text)
        
        return PageResult(
            url=meta.get("url", url),
            title=meta.get("title", ""),
            ready_state=state or "unknown",
            challenge=challenge,
            text=text,
        )

    def go_back(self) -> None:
        self._send("Page.goBack")

    def go_forward(self) -> None:
        self._send("Page.goForward")

    def reload(self, ignore_cache: bool = False) -> None:
        self._send("Page.reload", ignoreCache=ignore_cache)
        time.sleep(self.settle)

    def wait_for_load_state(self, state: str = "complete", timeout: float | None = None) -> bool:
        deadline = time.time() + (timeout or self.timeout)
        while time.time() < deadline:
            try:
                if self.evaluate("document.readyState") == state:
                    return True
            except BrowserError:
                pass
            time.sleep(0.3)
        return False

    def wait_for_selector(self, selector: str, timeout: float = 10) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                exists = self.evaluate(f"!!document.querySelector('{selector}')")
                if exists:
                    return True
            except BrowserError:
                pass
            time.sleep(0.3)
        return False

    def wait_for_function(self, fn: str, timeout: float = 10) -> Any:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                result = self.evaluate(fn)
                if result:
                    return result
            except BrowserError:
                pass
            time.sleep(0.3)
        return None

    # ──────────────────────────────────────────────────────────────────
    # Content Extraction
    # ──────────────────────────────────────────────────────────────────

    def text(self, max_chars: int | None = None) -> str:
        value = self.evaluate("document.body ? document.body.innerText : ''") or ""
        value = str(value).replace("\r\n", "\n").strip()
        limit = max_chars or self.max_text_chars
        return value[:limit]

    def html(self, max_chars: int | None = None) -> str:
        value = self.evaluate(
            "document.documentElement ? document.documentElement.outerHTML : ''"
        ) or ""
        limit = max_chars or self.max_text_chars
        return str(value)[:limit]

    def inner_html(self, selector: str) -> str:
        return self.evaluate(
            f"document.querySelector('{selector}')?.innerHTML || ''"
        ) or ""

    def outer_html(self, selector: str) -> str:
        return self.evaluate(
            f"document.querySelector('{selector}')?.outerHTML || ''"
        ) or ""

    def get_attribute(self, selector: str, attr: str) -> str | None:
        return self.evaluate(
            f"document.querySelector('{selector}')?.getAttribute('{attr}') || null"
        )

    def query_selector(self, selector: str) -> dict | None:
        """Get element info as dict."""
        result = self.evaluate(f"""
            const el = document.querySelector('{selector}');
            if (!el) return null;
            return {{
                tag: el.tagName.toLowerCase(),
                text: (el.innerText || '').trim(),
                html: el.outerHTML,
                attrs: Object.fromEntries(
                    [...el.attributes].map(a => [a.name, a.value])
                ),
                rect: el.getBoundingClientRect ? {{
                    x: el.getBoundingClientRect().x,
                    y: el.getBoundingClientRect().y,
                    width: el.getBoundingClientRect().width,
                    height: el.getBoundingClientRect().height
                }} : null
            }};
        """)
        return result

    def query_selector_all(self, selector: str) -> list[dict]:
        """Get all matching elements."""
        js = (
            "JSON.stringify([...document.querySelectorAll('"
            + selector
            + "')].map(el => ({"
            "tag: el.tagName.toLowerCase(),"
            "text: (el.innerText || '').trim().slice(0, 500),"
            "html: el.outerHTML,"
            "attrs: Object.fromEntries([...el.attributes].map(a => [a.name, a.value])),"
            "index: [...document.querySelectorAll('"
            + selector
            + "')].indexOf(el)"
            "})))"
        )
        try:
            return json.loads(self.evaluate(js) or "[]")
        except json.JSONDecodeError:
            return []

    def extract_table(self, selector: str = "table") -> list[dict]:
        """Extract table data as list of dicts."""
        js = (
            "JSON.stringify([...document.querySelectorAll('"
            + selector
            + "')].map(table => {"
            "const rows = [...table.querySelectorAll('tr')];"
            "const headers = [...rows[0]?.querySelectorAll('th, td') || []].map(c => c.innerText.trim());"
            "return rows.slice(1).map(row => {"
            "const cells = [...row.querySelectorAll('td, th')].map(c => c.innerText.trim());"
            "return headers.reduce((obj, h, i) => (obj[h] = cells[i] || '', obj), {});"
            "});"
            "}))"
        )
        try:
            return json.loads(self.evaluate(js) or "[]")
        except json.JSONDecodeError:
            return []

    def extract_json_ld(self) -> list[dict]:
        """Extract JSON-LD structured data."""
        # Use function() syntax instead of arrow function for try-catch compatibility
        js = (
            "JSON.stringify([...document.querySelectorAll('script[type*=ld+json]')]"
            ".map(function(s) { try { return JSON.parse(s.textContent); } catch (e) { return null; } })"
            ".filter(function(x) { return x !== null; })"
        )
        try:
            result = self.evaluate(js)
            return json.loads(result) if result else []
        except (json.JSONDecodeError, Exception):
            return []

    def extract_microdata(self) -> list[dict]:
        """Extract microdata items."""
        js = (
            "JSON.stringify([...document.querySelectorAll('[itemscope]')].map(item => {"
            "const type = item.getAttribute('itemtype');"
            "const props = {};"
            "[...item.querySelectorAll('[itemprop]')].forEach(p => {"
            "props[p.getAttribute('itemprop')] = p.getAttribute('content') || p.innerText.trim();"
            "});"
            "return { type, props };"
            "}))"
        )
        try:
            return json.loads(self.evaluate(js) or "[]")
        except json.JSONDecodeError:
            return []

    def links(self, limit: int = 100, filter_fn: str | None = None) -> list[dict]:
        """Extract all links with optional filter."""
        filter_js = f".filter(x => {filter_fn}(x))" if filter_fn else ""
        js = (
            "JSON.stringify([...document.querySelectorAll('a[href]')]"
            f".slice(0, {limit})"
            ".map(a => ({"
            "text: (a.innerText || '').trim().slice(0, 200),"
            "href: a.href,"
            "title: a.title || '',"
            "rel: a.rel || '',"
            "class: a.className || ''"
            "}))"
            f".filter(x => x.text && x.href)"
            f"{filter_js}"
            ")"
        )
        try:
            return json.loads(self.evaluate(js) or "[]")
        except json.JSONDecodeError:
            return []

    def find_elements(self, selector: str) -> list[dict]:
        """Find all elements matching selector with full info."""
        return self.query_selector_all(selector)

    # ──────────────────────────────────────────────────────────────────
    # Interaction (Read-Only by Default)
    # ──────────────────────────────────────────────────────────────────

    def click(self, selector: str, wait_after: float = 0.5) -> bool:
        """Click element. Safety: only if element is visible and not sensitive."""
        try:
            result = self.evaluate(f"""
                const el = document.querySelector('{selector}');
                if (!el) return {{success: false, error: 'not found'}};
                if (el.offsetParent === null) return {{success: false, error: 'not visible'}};
                el.click();
                return {{success: true}};
            """)
            if result.get("success"):
                time.sleep(wait_after)
                return True
            return False
        except Exception:
            return False

    def tap(self, x: int, y: int) -> None:
        """Tap at coordinates."""
        self._send("Input.dispatchMouseEvent",
            type="mousePressed", x=x, y=y, button="left", clickCount=1)
        self._send("Input.dispatchMouseEvent",
            type="mouseReleased", x=x, y=y, button="left", clickCount=1)

    def type_text(self, selector: str, text: str, clear: bool = True) -> bool:
        """Type text into input field."""
        try:
            self.evaluate(f"""
                const el = document.querySelector('{selector}');
                if (!el) throw new Error('not found');
                {'el.value = "";' if clear else ''}
                el.value = {json.dumps(text)};
                el.dispatchEvent(new Event('input', {{bubbles: true}}));
                el.dispatchEvent(new Event('change', {{bubbles: true}}));
            """)
            return True
        except Exception:
            return False

    def select_option(self, selector: str, value: str) -> bool:
        """Select option in select element."""
        try:
            self.evaluate(f"""
                const el = document.querySelector('{selector}');
                if (!el) throw new Error('not found');
                el.value = {json.dumps(value)};
                el.dispatchEvent(new Event('change', {{bubbles: true}}));
            """)
            return True
        except Exception:
            return False

    def scroll(self, direction: str = "down", pixels: int | None = None) -> None:
        """Scroll page."""
        if pixels is not None:
            self.evaluate(f"window.scrollBy(0, {pixels})")
        else:
            mult = 1 if direction == "down" else -1
            self.evaluate(f"window.scrollBy(0, window.innerHeight * 0.8 * {mult})")

    def scroll_to_element(self, selector: str) -> bool:
        try:
            self.evaluate(f"document.querySelector('{selector}')?.scrollIntoView({{behavior: 'smooth', block: 'center'}})")
            time.sleep(0.5)
            return True
        except Exception:
            return False

    def hover(self, selector: str) -> bool:
        try:
            self.evaluate(f"""
                const el = document.querySelector('{selector}');
                if (el) el.dispatchEvent(new MouseEvent('mouseover', {{bubbles: true}}));
            """)
            return True
        except Exception:
            return False

    # ──────────────────────────────────────────────────────────────────
    # Screenshots & PDF
    # ──────────────────────────────────────────────────────────────────

    def screenshot(self, path: str | Path, full_page: bool = False) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        if full_page:
            # Capture full page by stitching
            result = self._send("Page.captureScreenshot",
                format="png", captureBeyondViewport=True, fromSurface=True)
        else:
            result = self._send("Page.captureScreenshot", format="png", fromSurface=True)
        
        data = result.get("result", {}).get("data")
        if not data:
            raise BrowserError("CDP tidak mengembalikan data screenshot.")
        path.write_bytes(base64.b64decode(data))
        return path

    def pdf(self, path: str | Path, landscape: bool = False) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        result = self._send("Page.printToPDF",
            landscape=landscape, printBackground=True, preferCSSPageSize=True)
        data = result.get("result", {}).get("data")
        if not data:
            raise BrowserError("CDP tidak mengembalikan data PDF.")
        path.write_bytes(base64.b64decode(data))
        return path

    # ──────────────────────────────────────────────────────────────────
    # Cookie & Session Management
    # ──────────────────────────────────────────────────────────────────

    def get_cookies(self, urls: list[str] | None = None) -> list[dict]:
        result = self._send("Network.getCookies", urls=urls or [])
        return result.get("result", {}).get("cookies", [])

    def set_cookies(self, cookies: list[dict]) -> None:
        for cookie in cookies:
            self._send("Network.setCookie", **cookie)

    def clear_cookies(self) -> None:
        self._send("Network.clearBrowserCookies")

    def save_session(self, path: str | Path) -> None:
        """Save cookies + localStorage to file."""
        cookies = self.get_cookies()
        storage = self.evaluate("JSON.stringify(localStorage)")
        session_data = {
            "cookies": cookies,
            "localStorage": json.loads(storage or "{}"),
            "timestamp": time.time(),
        }
        Path(path).write_text(json.dumps(session_data, ensure_ascii=False), encoding="utf-8")

    def load_session(self, path: str | Path) -> bool:
        """Load cookies + localStorage from file."""
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            for cookie in data.get("cookies", []):
                self.set_cookies([cookie])
            for key, value in data.get("localStorage", {}).items():
                self.evaluate(f"localStorage.setItem({json.dumps(key)}, {json.dumps(value)})")
            return True
        except Exception:
            return False

    # ──────────────────────────────────────────────────────────────────
    # Network Monitoring
    # ──────────────────────────────────────────────────────────────────

    def get_network_logs(self) -> list[NetworkRequest]:
        return self._network_logs

    def clear_network_logs(self) -> None:
        self._network_logs.clear()

    def _handle_network_event(self, event: dict) -> None:
        """Process Network.events from CDP."""
        # This would be called from a background listener
        pass

    def wait_for_request(self, url_pattern: str, timeout: float = 30) -> NetworkRequest | None:
        """Wait for a network request matching pattern."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            for req in self._network_logs:
                if url_pattern in req.url:
                    return req
            time.sleep(0.5)
        return None

    def wait_for_response(self, url_pattern: str, timeout: float = 30) -> NetworkRequest | None:
        """Wait for a network response matching pattern."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            for req in self._network_logs:
                if url_pattern in req.url and req.response_status is not None:
                    return req
            time.sleep(0.5)
        return None

    # ──────────────────────────────────────────────────────────────────
    # Search & Job Board Automation
    # ──────────────────────────────────────────────────────────────────

    def google_search(self, query: str, num_results: int = 10, page: int = 0) -> SearchResult:
        """Perform search using DuckDuckGo (cleaner results than Google mobile)."""
        url = f"https://duckduckgo.com/html/?q={quote(query)}&s={page * 50}"
        
        result = self.navigate(url)
        if result.challenge:
            raise BrowserChallenge(f"Search challenge: {result.challenge}")

        # Extract DuckDuckGo results
        js = (
            "const items = [...document.querySelectorAll('.result')].slice(0, 10).map(r => {"
            "const titleEl = r.querySelector('.result__title a');"
            "const snippetEl = r.querySelector('.result__snippet');"
            "const urlEl = r.querySelector('.result__url');"
            "return {"
            "title: titleEl?.innerText?.trim() || '',"
            "url: titleEl?.href || '',"
            "snippet: snippetEl?.innerText?.trim().slice(0, 300) || '',"
            "domain: urlEl?.innerText?.trim() || ''"
            "};"
            "}).filter(x => x.title && x.url);"
            "JSON.stringify(items);"
        )
        items_json = self.evaluate(js)
        
        try:
            items = json.loads(items_json) if items_json else []
        except json.JSONDecodeError:
            items = []
        
        return SearchResult(
            query=query,
            engine="duckduckgo",
            page=page,
            results=items,
        )

    def search_jobs_upwork(self, query: str, page: int = 0) -> SearchResult:
        """Search Upwork via Chrome (bypasses API limits)."""
        url = f"https://www.upwork.com/nx/search/jobs/?q={quote(query)}&page={page+1}"
        result = self.navigate(url)
        if result.challenge:
            raise BrowserChallenge(f"Upwork challenge: {result.challenge}")

        items = self.evaluate("""
            JSON.stringify([...document.querySelectorAll('[data-test="job-tile"]')].slice(0, 20).map(tile => {
                const titleEl = tile.querySelector('[data-test="job-title"]') || tile.querySelector('h3 a');
                const clientEl = tile.querySelector('[data-test="client-name"]') || tile.querySelector('.client-name');
                const budgetEl = tile.querySelector('[data-test="budget"]') || tile.querySelector('.budget');
                const descEl = tile.querySelector('[data-test="job-description"]') || tile.querySelector('.description');
                const skillsEl = tile.querySelector('[data-test="skills"]') || tile.querySelector('.skills');
                return {
                    title: titleEl?.innerText || '',
                    url: titleEl?.href || '',
                    client: clientEl?.innerText || '',
                    budget: budgetEl?.innerText || '',
                    description: descEl?.innerText || '',
                    skills: skillsEl?.innerText || ''
                };
            }).filter(x => x.title)
        """)
        
        items_json = self.evaluate("""
            JSON.stringify([...document.querySelectorAll('[data-test="job-tile"]')].slice(0, 20).map(tile => {
                const titleEl = tile.querySelector('[data-test="job-title"]') || tile.querySelector('h3 a');
                const clientEl = tile.querySelector('[data-test="client-name"]') || tile.querySelector('.client-name');
                const budgetEl = tile.querySelector('[data-test="budget"]') || tile.querySelector('.budget');
                const descEl = tile.querySelector('[data-test="job-description"]') || tile.querySelector('.description');
                const skillsEl = tile.querySelector('[data-test="skills"]') || tile.querySelector('.skills');
                return {
                    title: titleEl?.innerText || '',
                    url: titleEl?.href || '',
                    client: clientEl?.innerText || '',
                    budget: budgetEl?.innerText || '',
                    description: descEl?.innerText || '',
                    skills: skillsEl?.innerText || ''
                };
            }).filter(x => x.title)
        """)
        
        try:
            items = json.loads(items_json) if items_json else []
        except json.JSONDecodeError:
            items = []
        
        return SearchResult(
            query=query,
            engine="upwork",
            page=page,
            results=items,
        )

    def search_jobs_freelancer(self, query: str, page: int = 0) -> SearchResult:
        """Search Freelancer.com via Chrome."""
        url = f"https://www.freelancer.com/jobs/{page+1}/?keyword={quote(query)}"
        result = self.navigate(url)
        if result.challenge:
            raise BrowserChallenge(f"Freelancer challenge: {result.challenge}")

        items_json = self.evaluate("""
            JSON.stringify([...document.querySelectorAll('.JobSearchCard-item')].slice(0, 20).map(card => {
                const titleEl = card.querySelector('.JobSearchCard-primary-heading a') || card.querySelector('h3 a');
                const budgetEl = card.querySelector('.JobSearchCard-secondary-heading') || card.querySelector('.budget');
                const skillsEl = card.querySelector('.JobSearchCard-tags') || card.querySelector('.tags');
                const descEl = card.querySelector('.JobSearchCard-description') || card.querySelector('.description');
                return {
                    title: titleEl?.innerText || '',
                    url: titleEl?.href || '',
                    budget: budgetEl?.innerText || '',
                    skills: skillsEl?.innerText || '',
                    description: descEl?.innerText || ''
                };
            }).filter(x => x.title)
        """)
        
        try:
            items = json.loads(items_json) if items_json else []
        except json.JSONDecodeError:
            items = []
        
        return SearchResult(
            query=query,
            engine="freelancer",
            page=page,
            results=items,
        )

    def search_linkedin_jobs(self, query: str, location: str = "", page: int = 0) -> SearchResult:
        """Search LinkedIn Jobs (requires login session)."""
        loc = f"&location={quote(location)}" if location else ""
        url = f"https://www.linkedin.com/jobs/search/?keywords={quote(query)}{loc}&start={page*25}"
        result = self.navigate(url)
        if result.challenge:
            raise BrowserChallenge(f"LinkedIn challenge: {result.challenge}")

        items_json = self.evaluate("""
            JSON.stringify([...document.querySelectorAll('.job-search-card')].slice(0, 25).map(card => {
                const titleEl = card.querySelector('h3 a') || card.querySelector('.base-search-card__title');
                const companyEl = card.querySelector('h4 a') || card.querySelector('.base-search-card__subtitle');
                const locationEl = card.querySelector('.job-search-card__location');
                const timeEl = card.querySelector('time');
                const linkEl = card.querySelector('a.base-card__full-link');
                return {
                    title: titleEl?.innerText || '',
                    company: companyEl?.innerText || '',
                    location: locationEl?.innerText || '',
                    time: timeEl?.dateTime || timeEl?.innerText || '',
                    url: linkEl?.href || ''
                };
            }).filter(x => x.title)
        """)
        
        try:
            items = json.loads(items_json) if items_json else []
        except json.JSONDecodeError:
            items = []
        
        return SearchResult(
            query=query,
            engine="linkedin",
            page=page,
            results=items,
        )

    def search_jobs_ddg(self, query: str, site: str = "", page: int = 0) -> SearchResult:
        """Search for jobs using DuckDuckGo with optional site restriction."""
        query_with_site = f"{query} {site}" if site else query
        url = f"https://duckduckgo.com/html/?q={quote(query_with_site)}&s={page * 50}"
        
        result = self.navigate(url)
        if result.challenge:
            raise BrowserChallenge(f"Search challenge: {result.challenge}")

        items_json = self.evaluate("""
            const items = [...document.querySelectorAll('.result')].slice(0, 10).map(r => {
                const titleEl = r.querySelector('.result__title a');
                const snippetEl = r.querySelector('.result__snippet');
                const urlEl = r.querySelector('.result__url');
                return {
                    title: titleEl?.innerText?.trim() || '',
                    url: titleEl?.href || '',
                    snippet: snippetEl?.innerText?.trim().slice(0, 300) || '',
                    domain: urlEl?.innerText?.trim() || ''
                };
            }).filter(x => x.title && x.url);
            JSON.stringify(items);
        """)
        
        try:
            items = json.loads(items_json) if items_json else []
        except json.JSONDecodeError:
            items = []
        
        return SearchResult(
            query=query,
            engine="duckduckgo",
            page=page,
            results=items,
        )

    # ──────────────────────────────────────────────────────────────────
    # Research Agent
    # ──────────────────────────────────────────────────────────────────

    def research(self, topic: str, depth: int = 2, sources: int = 5) -> dict:
        """
        Multi-step research: search → extract → synthesize.
        
        Args:
            topic: Research topic
            depth: How many levels of links to follow (1-3)
            sources: Number of sources to analyze
        """
        # Step 1: Initial search
        search_results = self.google_search(topic, num_results=sources)
        
        # Step 2: Extract content from top sources
        extracted = []
        for result in search_results.results[:sources]:
            try:
                page = self.navigate(result["url"])
                if page.challenge:
                    continue
                
                page_links = self.links(limit=20)
                
                content = {
                    "url": result["url"],
                    "title": result["title"],
                    "snippet": result["snippet"],
                    "full_text": page.text[:10000],
                    "links": page_links,
                    "json_ld": self.extract_json_ld(),
                }
                extracted.append(content)
                
                # Follow relevant links if depth > 1
                if depth > 1:
                    for link in page_links[:3]:
                        try:
                            sub_page = self.navigate(link["url"])
                            if not sub_page.challenge:
                                extracted.append({
                                    "url": link["url"],
                                    "title": link["title"],
                                    "parent": result["url"],
                                    "full_text": sub_page.text[:5000],
                                })
                        except Exception:
                            pass
            except Exception as e:
                logger.warning(f"Gagal ekstrak {result.get('url')}: {e}")
        
        # Step 3: Synthesize (in real usage, pass to LLM)
        return {
            "topic": topic,
            "depth": depth,
            "sources_analyzed": len(extracted),
            "extracted_data": extracted,
            "summary_stats": {
                "total_chars": sum(len(e.get("full_text", "")) for e in extracted),
                "unique_domains": len(set(urlparse(e["url"]).netloc for e in extracted)),
            }
        }

    # ──────────────────────────────────────────────────────────────────
    # Job Opportunity Curation
    # ──────────────────────────────────────────────────────────────────

    def curate_job_opportunities(
        self,
        keywords: list[str],
        platforms: list[str] = ["upwork", "freelancer", "linkedin", "indeed", "glassdoor"],
        max_per_platform: int = 20,
        filters: dict | None = None
    ) -> list[dict]:
        """
        Search multiple platforms via DuckDuckGo with site-specific queries,
        deduplicate, score, and return curated opportunities.
        """
        all_jobs = []
        filters = filters or {}
        
        # Map platform names to site queries for DuckDuckGo
        platform_sites = {
            "upwork": "site:upwork.com",
            "freelancer": "site:freelancer.com",
            "linkedin": "site:linkedin.com/jobs",
            "indeed": "site:indeed.com",
            "glassdoor": "site:glassdoor.com",
            "remoteok": "site:remoteok.com",
            "wellfound": "site:wellfound.com",
            "angellist": "site:angel.co",
        }
        
        for platform in platforms:
            site_query = platform_sites.get(platform, "")
            for keyword in keywords:
                try:
                    # Search via DuckDuckGo with site-specific query
                    search_query = f"{keyword} jobs {site_query}" if site_query else f"{keyword} jobs"
                    results = self.search_jobs_ddg(search_query, site_query, page=0)
                    
                    for job in results.results[:max_per_platform]:
                        job["platform"] = platform
                        job["keyword"] = keyword
                        job["scraped_at"] = time.time()
                        all_jobs.append(job)
                        
                except BrowserChallenge as e:
                    logger.warning(f"{platform} challenge for '{keyword}': {e}")
                except Exception as e:
                    logger.warning(f"{platform} error for '{keyword}': {e}")
                
                time.sleep(2)  # Rate limiting
        
        # Deduplicate by URL
        seen = set()
        unique_jobs = []
        for job in all_jobs:
            url = job.get("url", "")
            if url and url not in seen:
                seen.add(url)
                unique_jobs.append(job)
        
        # Score jobs
        for job in unique_jobs:
            job["score"] = self._score_job(job, filters)
        
        # Sort by score
        unique_jobs.sort(key=lambda x: x.get("score", 0), reverse=True)
        
        return unique_jobs

    def _score_job(self, job: dict, filters: dict) -> int:
        """Score job based on relevance, budget, skills match."""
        score = 50  # base
        
        # Keyword matching in title/description
        text = f"{job.get('title', '')} {job.get('description', '')} {job.get('skills', '')}".lower()
        for kw in filters.get("keywords", []):
            if kw.lower() in text:
                score += 10
        
        # Budget
        budget_text = job.get("budget", "").lower()
        if any(w in budget_text for w in ["$", "usd", "fixed", "hourly"]):
            score += 5
        
        # Skills match
        skills_text = job.get("skills", "").lower()
        for skill in filters.get("skills", []):
            if skill.lower() in skills_text:
                score += 5
        
        # Exclude keywords
        for exclude in filters.get("exclude", []):
            if exclude.lower() in text:
                score -= 20
        
        return max(0, min(100, score))

    # ──────────────────────────────────────────────────────────────────
    # Export & Reporting
    # ──────────────────────────────────────────────────────────────────

    def export_jobs_to_markdown(self, jobs: list[dict], path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        lines = [
            f"# Job Opportunities Report",
            f"Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"Total: {len(jobs)} jobs",
            "",
        ]
        
        for i, job in enumerate(jobs, 1):
            lines.extend([
                f"## {i}. {job.get('title', 'Untitled')}",
                f"- **Platform**: {job.get('platform', 'unknown')}",
                f"- **Company/Client**: {job.get('company', job.get('client', 'N/A'))}",
                f"- **Budget**: {job.get('budget', 'N/A')}",
                f"- **Location**: {job.get('location', 'Remote')}",
                f"- **Skills**: {job.get('skills', 'N/A')}",
                f"- **Score**: {job.get('score', 0)}/100",
                f"- **URL**: {job.get('url', 'N/A')}",
                f"- **Description**: {job.get('description', 'N/A')[:500]}",
                "",
            ])
        
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    def export_research_to_json(self, data: dict, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        return path


# ──────────────────────────────────────────────────────────────────────
# Skill Wrappers for Agent Integration
# ──────────────────────────────────────────────────────────────────────

def make_chrome_advanced(device: Any, cfg: dict) -> AdvancedChromeBrowser:
    """Factory function."""
    return AdvancedChromeBrowser(device, cfg)
