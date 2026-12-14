"""Kontrol Chrome Android lewat Chrome DevTools Protocol (CDP).

Chrome di HP membuka socket `chrome_devtools_remote` ketika USB debugging
aktif. Kita forward ke localhost lalu bicara WebSocket — jauh lebih stabil
daripada menebak koordinat UI, dan tetap memakai browser asli HP (cookie,
render, anti-bot yang lolos dari curl PC).

Modul ini read-only secara default: navigasi, baca teks, ekstrak elemen,
screenshot. Tidak ada pengisian form login/kredensial.
"""
from __future__ import annotations

import base64
import json
import subprocess
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests
import websocket

from modules.errors import BrowserChallenge, BrowserError, SafetyViolation
from modules.logging import get_logger
from modules.safety import SafetyPolicy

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
)


def validate_url(url: str, cfg: dict) -> str:
    """Validasi URL dengan policy yang sama seperti aksi device."""
    decision = SafetyPolicy(cfg).check_url(url)
    if not decision.allowed:
        raise SafetyViolation(decision.reason)
    return url.strip()


def detect_challenge(title: str, text: str = "") -> str:
    """Return marker kalau halaman menampilkan bot challenge."""
    haystack = f"{title}\n{text[:1200]}".lower()
    for marker in CHALLENGE_MARKERS:
        if marker in haystack:
            return marker
    return ""


def _json_eval(expression: str, value: Any) -> str:
    """Sisipkan nilai Python sebagai literal JSON ke dalam ekspresi JS."""
    return expression.replace("__VALUE__", json.dumps(value, ensure_ascii=False))


class ChromeBrowser:
    def __init__(self, device: Any, cfg: dict):
        self.device = device
        self.cfg = cfg
        settings = cfg.get("browser") or {}
        self.port = int(settings.get("cdp_port", 9222))
        self.timeout = float(settings.get("timeout", 30))
        self.package = str(settings.get("package", "com.android.chrome"))
        self.settle = float(settings.get("settle_seconds", 0.8))
        self.max_text_chars = int(settings.get("max_text_chars", 12000))
        self.policy = SafetyPolicy(cfg)
        self.logger = get_logger("browser")
        self._ws: websocket.WebSocket | None = None
        self._target: dict | None = None
        self._msg_id = 0

    # ------------------------------------------------------------------ koneksi
    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def _forward(self) -> None:
        proc = subprocess.run(
            [
                "adb",
                "-s",
                self.device.serial,
                "forward",
                f"tcp:{self.port}",
                "localabstract:chrome_devtools_remote",
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode != 0 or "error" in output.lower():
            raise BrowserError(
                f"adb forward CDP gagal: {output.strip() or 'tanpa output'}"
            )

    def _version(self) -> dict | None:
        try:
            response = requests.get(f"{self.base}/json/version", timeout=4)
            if response.status_code == 200:
                return response.json()
        except requests.RequestException:
            return None
        return None

    def _start_chrome(self) -> None:
        self.device.shell(
            f"monkey -p {self.package} -c android.intent.category.LAUNCHER 1"
        )

    def _focus_chrome(self) -> None:
        """Chrome background = tab frozen; CDP akan menggantung.

        Selalu bawa Chrome ke foreground sebelum bicara CDP.
        """
        if self.device.current_app()["package"] == self.package:
            return
        self._start_chrome()
        for _ in range(24):
            time.sleep(0.4)
            if self.device.current_app()["package"] == self.package:
                time.sleep(0.4)
                return
        raise BrowserError(
            f"Chrome ({self.package}) tidak bisa dibawa ke foreground."
        )

    def ensure_connection(self) -> dict:
        """Pastikan forward + Chrome foreground + WebSocket siap."""
        if self._ws is not None:
            return self._version() or {}
        self._forward()
        version = self._version()
        if version is None:
            self.logger.info("Chrome belum merespons CDP, mencoba membuka Chrome")
            self._start_chrome()
            for _ in range(20):
                time.sleep(0.5)
                version = self._version()
                if version is not None:
                    break
        if version is None:
            raise BrowserError(
                "CDP Chrome tidak aktif. Pastikan Chrome terpasang, USB debugging "
                "aktif, lalu jalankan: adb forward tcp:9222 "
                "localabstract:chrome_devtools_remote"
            )
        self._focus_chrome()
        target = self._pick_target()
        try:
            requests.get(
                f"{self.base}/json/activate/{target['id']}", timeout=5
            )
        except requests.RequestException:
            pass
        time.sleep(0.4)
        self._connect(target)
        return version

    def _pick_target(self) -> dict:
        try:
            targets = requests.get(f"{self.base}/json", timeout=6).json()
        except (requests.RequestException, ValueError) as exc:
            raise BrowserError(f"Gagal membaca target CDP: {exc}") from exc
        pages = [
            item
            for item in targets
            if item.get("type") == "page" and item.get("webSocketDebuggerUrl")
        ]
        if not pages:
            # Chrome baru dibuka dan belum punya tab biasa.
            try:
                requests.put(
                    f"{self.base}/json/new?{quote('about:blank')}", timeout=6
                )
                time.sleep(0.5)
                pages = [
                    item
                    for item in requests.get(f"{self.base}/json", timeout=6).json()
                    if item.get("type") == "page" and item.get("webSocketDebuggerUrl")
                ]
            except (requests.RequestException, ValueError) as exc:
                raise BrowserError(f"Gagal membuat tab Chrome: {exc}") from exc
        if not pages:
            raise BrowserError("Tidak ada page target CDP di Chrome.")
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
        except Exception as exc:  # noqa: BLE001
            self._ws = None
            raise BrowserError(f"WebSocket CDP gagal: {exc}") from exc

    def close(self) -> None:
        if self._ws is not None:
            try:
                self._ws.close()
            except Exception:  # noqa: BLE001
                pass
        self._ws = None
        self._target = None

    def __enter__(self) -> "ChromeBrowser":
        self.ensure_connection()
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    # ---------------------------------------------------------------------- cdp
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
                        raise BrowserError(
                            f"CDP {method} error: {payload['error']}"
                        )
                    return payload
        except websocket.WebSocketTimeoutException as exc:
            raise BrowserError(f"CDP {method} timeout ({self.timeout}s)") from exc
        except websocket.WebSocketConnectionClosedException as exc:
            self.close()
            raise BrowserError(f"Koneksi CDP tertutup saat {method}") from exc
        except json.JSONDecodeError as exc:
            raise BrowserError(f"Respons CDP bukan JSON: {exc}") from exc

    def evaluate(self, expression: str) -> Any:
        last_error: Exception | None = None
        for _ in range(3):
            try:
                result = self._send(
                    "Runtime.evaluate",
                    expression=expression,
                    returnByValue=True,
                    awaitPromise=True,
                )
                details = result.get("result", {}).get("exceptionDetails")
                if details:
                    message = (
                        details.get("exception", {}).get("description")
                        or details.get("text")
                        or "eksekusi JS gagal"
                    )
                    raise BrowserError(str(message))
                return result.get("result", {}).get("result", {}).get("value")
            except BrowserError as exc:
                last_error = exc
                if "context" not in str(exc).lower():
                    raise
                time.sleep(0.4)
        raise last_error or BrowserError("evaluate gagal")

    # ------------------------------------------------------------------- navigasi
    def navigate(self, url: str, wait: bool = True) -> dict:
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
                if state == "complete":
                    break
                time.sleep(0.4)
            time.sleep(self.settle)

        info = self.evaluate(
            "JSON.stringify({url: location.href, title: document.title})"
        )
        try:
            meta = json.loads(info or "{}")
        except json.JSONDecodeError:
            meta = {}
        snippet = self.text(600)
        challenge = detect_challenge(meta.get("title", ""), snippet)
        return {
            "url": meta.get("url", url),
            "title": meta.get("title", ""),
            "ready": state or "unknown",
            "challenge": challenge,
        }

    def text(self, max_chars: int | None = None) -> str:
        value = self.evaluate(
            "document.body ? document.body.innerText : ''"
        ) or ""
        value = str(value).replace("\r\n", "\n").strip()
        limit = max_chars or self.max_text_chars
        return value[:limit]

    def html(self, max_chars: int | None = None) -> str:
        value = self.evaluate(
            "document.documentElement ? document.documentElement.outerHTML : ''"
        ) or ""
        limit = max_chars or self.max_text_chars
        return str(value)[:limit]

    def links(self, limit: int = 50) -> list[dict]:
        expression = _json_eval(
            """JSON.stringify([...document.querySelectorAll('a[href]')]
                .slice(0, __VALUE__)
                .map(a => ({text: (a.innerText || '').trim().slice(0, 160),
                            href: a.href}))
                .filter(x => x.text && x.href))""",
            limit,
        )
        try:
            return json.loads(self.evaluate(expression) or "[]")
        except json.JSONDecodeError:
            return []

    def articles(self, selector: str = "article", limit: int = 20) -> list[dict]:
        expression = (
            "JSON.stringify([...document.querySelectorAll(__SELECTOR__)]"
            ".slice(0, __LIMIT__).map(node => ({"
            "text: (node.innerText || '').trim(),"
            "links: [...node.querySelectorAll('a[href]')].map(a => ({"
            "text: (a.innerText || '').trim(), href: a.href"
            "})).filter(x => x.text && x.href).slice(0, 6)"
            "})))"
        )
        expression = expression.replace(
            "__SELECTOR__", json.dumps(selector, ensure_ascii=False)
        ).replace("__LIMIT__", str(max(1, int(limit))))
        try:
            return json.loads(self.evaluate(expression) or "[]")
        except json.JSONDecodeError:
            return []

    def screenshot(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        result = self._send(
            "Page.captureScreenshot", format="png", fromSurface=True
        )
        data = result.get("result", {}).get("data")
        if not data:
            raise BrowserError("CDP tidak mengembalikan data screenshot.")
        path.write_bytes(base64.b64decode(data))
        return path

    def bring_to_front(self) -> None:
        self._send("Page.bringToFront")
        self.device.shell(
            f"am start -a android.intent.action.VIEW -d {self._target_url()} "
            f"{self.package}"
        )

    def _target_url(self) -> str:
        try:
            return str(self.evaluate("location.href") or "about:blank")
        except BrowserError:
            return "about:blank"

    # ------------------------------------------------------------------- helper
    def open_and_read(
        self, url: str, max_chars: int = 4000, screenshot: str | Path | None = None
    ) -> dict:
        meta = self.navigate(url)
        if meta.get("challenge"):
            raise BrowserChallenge(
                f"Halaman {meta['url']} menampilkan bot challenge "
                f"('{meta['challenge']}'). Serahkan ke manusia."
            )
        text = self.text(max_chars)
        shot = ""
        if screenshot:
            shot = str(self.screenshot(screenshot))
        return {**meta, "text": text, "screenshot": shot}
