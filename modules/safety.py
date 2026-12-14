"""Safety policy: paket finansial, teks sensitif, URL, dan shell berisiko."""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from modules.errors import SafetyViolation


@dataclass
class Decision:
    allowed: bool
    reason: str = ""
    requires_confirmation: bool = False


def _pattern_matches(pattern: str, text: str) -> bool:
    pattern = pattern.lower().strip()
    if not pattern:
        return False
    if len(pattern) <= 3:
        return re.search(rf"\b{re.escape(pattern)}\b", text) is not None
    return pattern in text


class SafetyPolicy:
    def __init__(self, cfg: dict):
        safety = cfg.get("safety", {})
        self.blocked_packages = {
            str(p).strip().lower() for p in safety.get("blocked_packages", []) if str(p).strip()
        }
        self.blocked_patterns = [
            str(p).strip().lower()
            for p in safety.get("blocked_text_patterns", [])
            if str(p).strip()
        ]
        self.blocked_domains = {
            str(d).strip().lower().lstrip(".")
            for d in safety.get("blocked_domains", [])
            if str(d).strip()
        }
        self.blocked_shell_patterns = [
            " ".join(str(p).lower().split())
            for p in safety.get("blocked_shell_patterns", [])
            if str(p).strip()
        ]
        self.confirm_actions = {
            str(a).strip().lower() for a in safety.get("confirm_actions", []) if str(a).strip()
        }

    # ---------------------------------------------------------------- packages
    def check_package(self, package: str) -> Decision:
        package = (package or "").strip().lower()
        if not package:
            return Decision(False, "Package kosong.")
        for blocked in self.blocked_packages:
            if package == blocked or package.startswith(blocked + "."):
                return Decision(
                    False,
                    f"Package {package} diblokir (finansial/kredensial).",
                )
        return Decision(True)

    # -------------------------------------------------------------------- text
    def check_text(self, text: str) -> Decision:
        normalized = (text or "").lower()
        for pattern in self.blocked_patterns:
            if _pattern_matches(pattern, normalized):
                return Decision(
                    False,
                    f"Teks mengandung pola sensitif '{pattern}' — diblokir.",
                )
        return Decision(True)

    # --------------------------------------------------------------------- url
    def check_url(self, url: str) -> Decision:
        raw = (url or "").strip()
        if not raw:
            return Decision(False, "URL kosong.")
        try:
            parsed = urlparse(raw)
        except ValueError as exc:
            return Decision(False, f"URL tidak valid: {exc}")
        if parsed.scheme not in {"http", "https"}:
            return Decision(
                False,
                f"Skema URL '{parsed.scheme or '-'}' diblokir. Hanya http/https.",
            )
        host = (parsed.hostname or "").lower().strip(".")
        if not host:
            return Decision(False, "URL tidak punya host.")
        for blocked in self.blocked_domains:
            if host == blocked or host.endswith("." + blocked):
                return Decision(
                    False,
                    f"Domain {host} diblokir (finansial/kredensial).",
                )
        return Decision(True)

    # ------------------------------------------------------------------- shell
    def check_shell(self, command: str) -> Decision:
        normalized = " ".join((command or "").lower().split())
        if not normalized:
            return Decision(False, "Perintah shell kosong.")
        for pattern in self.blocked_shell_patterns:
            if pattern and pattern in normalized:
                return Decision(
                    False,
                    f"Perintah mengandung pola berbahaya '{pattern}' — diblokir.",
                )
        return Decision(True)

    # ------------------------------------------------------------------ action
    def check_action(self, action: str, params: dict | None = None) -> Decision:
        params = params or {}
        action = (action or "").strip().lower()
        if action in self.confirm_actions and not params.get("_confirmed"):
            return Decision(
                False,
                f"Aksi '{action}' butuh konfirmasi eksplisit (--yes).",
                requires_confirmation=True,
            )
        return Decision(True)

    # ------------------------------------------------------------------ asserts
    def assert_package(self, package: str) -> None:
        decision = self.check_package(package)
        if not decision.allowed:
            raise SafetyViolation(decision.reason)

    def assert_text(self, text: str) -> None:
        decision = self.check_text(text)
        if not decision.allowed:
            raise SafetyViolation(decision.reason)

    def assert_url(self, url: str) -> None:
        decision = self.check_url(url)
        if not decision.allowed:
            raise SafetyViolation(decision.reason)

    def assert_shell(self, command: str) -> None:
        decision = self.check_shell(command)
        if not decision.allowed:
            raise SafetyViolation(decision.reason)

    def assert_action(self, action: str, params: dict | None = None) -> None:
        decision = self.check_action(action, params)
        if not decision.allowed:
            raise SafetyViolation(decision.reason)
