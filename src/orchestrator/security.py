"""
Security Gateway - Command allowlisting, rate limiting, audit logging.
"""
from __future__ import annotations

import time
from typing import Dict, Any, List, Set
from collections import defaultdict
from dataclasses import dataclass

from shared.protocol import Envelope, MessageType


@dataclass
class SecurityConfig:
    allowed_commands: Set[str] = None
    blocked_commands: Set[str] = None
    rate_limits: Dict[str, int] = None  # command -> max per minute
    require_confirmation: Set[str] = None


class SecurityGateway:
    """Security policy enforcement for agent commands."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        sec_config = config.get("security", {})

        self.allowed_commands = set(sec_config.get("allowed_commands", [
            "getprop", "settings_get", "settings_put", "pm_list", "pm_uninstall",
            "am_start", "am_force_stop", "dumpsys", "cmd", "screencap",
            "screenrecord", "input_tap", "input_swipe", "input_text", "input_keyevent",
            "cat", "ls", "stat", "python", "node", "pip", "playwright",
            "navigate", "evaluate", "click", "type", "screenshot", "get_page_content",
            "get_page_text", "list_tabs", "close_tab",
        ]))

        self.blocked_commands = set(sec_config.get("blocked_commands", [
            "rm", "reboot", "su", "mount", "format", "dd", "flash",
            "fastboot", "unlock", "wipe",
        ]))

        self.rate_limits = sec_config.get("rate_limits", {
            "default": 60,
            "screencap": 10,
            "screenrecord": 2,
            "input_tap": 30,
            "input_swipe": 30,
            "navigate": 20,
            "screenshot": 10,
        })

        self.require_confirmation = set(sec_config.get("require_confirmation", [
            "pm_uninstall", "settings_put", "cmd", "screenrecord",
        ]))

        # Rate limiting state
        self._command_counts: Dict[str, Dict[str, List[float]]] = defaultdict(lambda: defaultdict(list))

        # Audit log
        self.audit_log: List[Dict] = []

    def check(self, envelope: Envelope) -> bool:
        """Check if envelope passes security policy."""
        if envelope.msg_type != MessageType.EXECUTE:
            return True

        command = envelope.payload.get("command", "")
        adapter = envelope.payload.get("adapter", "adb")

        # Check blocked
        if command in self.blocked_commands:
            self._audit(envelope, "blocked", f"Command {command} is blocked")
            return False

        # Check allowed (if allowlist is configured)
        if self.allowed_commands and command not in self.allowed_commands:
            self._audit(envelope, "denied", f"Command {command} not in allowlist")
            return False

        # Rate limiting
        if not self._check_rate_limit(envelope.source, command):
            self._audit(envelope, "rate_limited", f"Rate limit exceeded for {command}")
            return False

        # Confirmation required (in production, would prompt user)
        if command in self.require_confirmation:
            self._audit(envelope, "confirmation_required", f"Command {command} requires confirmation")
            # For now, allow but log
            pass

        self._audit(envelope, "allowed", f"Command {command} allowed")
        return True

    def _check_rate_limit(self, source: str, command: str) -> bool:
        now = time.time()
        minute_ago = now - 60

        # Clean old entries
        counts = self._command_counts[source][command]
        while counts and counts[0] < minute_ago:
            counts.pop(0)

        limit = self.rate_limits.get(command, self.rate_limits.get("default", 60))
        if len(counts) >= limit:
            return False

        counts.append(now)
        return True

    def _audit(self, envelope: Envelope, decision: str, reason: str):
        entry = {
            "timestamp": time.time(),
            "source": envelope.source,
            "target": envelope.target,
            "msg_type": envelope.msg_type.value,
            "command": envelope.payload.get("command", "") if envelope.msg_type == MessageType.EXECUTE else "",
            "decision": decision,
            "reason": reason,
            "correlation_id": envelope.correlation_id,
        }
        self.audit_log.append(entry)

        # Keep last 10000 entries
        if len(self.audit_log) > 10000:
            self.audit_log = self.audit_log[-10000:]

    def get_audit_log(self, limit: int = 100) -> List[Dict]:
        return self.audit_log[-limit:]

    def get_rate_limit_status(self, source: str) -> Dict[str, Any]:
        now = time.time()
        minute_ago = now - 60
        status = {}

        for command, counts in self._command_counts.get(source, {}).items():
            recent = [c for c in counts if c > minute_ago]
            limit = self.rate_limits.get(command, self.rate_limits.get("default", 60))
            status[command] = {
                "used": len(recent),
                "limit": limit,
                "remaining": max(0, limit - len(recent)),
            }

        return status