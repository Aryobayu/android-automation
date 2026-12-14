"""Config loader + validation."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

from modules.errors import ConfigError

ROOT = Path(__file__).resolve().parents[1]

DEFAULTS: dict[str, Any] = {
    "agent": {
        "name": "Deeps Phone Agent",
        "version": "0.3.0",
        "max_steps": 30,
        "max_seconds": 600,
        "db_path": "runs/agent.db",
        "log_dir": "logs",
        "artifact_retention_runs": 100,
    },
    "device": {
        "serial": "",
        "timeout": 20,
        "auto_discover": True,
        "reconnect_attempts": 3,
        "min_battery": 10,
        "min_storage_gb": 1,
    },
    "paths": {
        "screenshots": "screenshots",
        "reports": "reports",
        "runs": "runs",
        "artifacts": "artifacts",
        "flows": "flows",
        "workflows": "workflows",
    },
    "safety": {
        "blocked_packages": [],
        "blocked_text_patterns": [],
        "blocked_domains": [],
        "blocked_shell_patterns": [],
        "confirm_actions": ["install", "uninstall", "clear_data"],
    },
    "browser": {
        "cdp_port": 9222,
        "timeout": 30,
        "package": "com.android.chrome",
        "settle_seconds": 0.8,
        "max_text_chars": 12000,
    },
    "files": {
        "work_dir": "/sdcard/agent/files",
    },
    "termux": {
        "work_dir": "/sdcard/agent/termux",
        "timeout": 90,
        "fresh": True,
    },
    "opportunities": {
        "sources": ["freelancer", "upwork"],
        "queries": ["android qa", "android app testing", "mobile app test"],
        "freelancer_limit": 20,
        "upwork_limit": 12,
    },
    "planner": {
        "mode": "rule",
        "llm": {
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o-mini",
            "api_key_env": "OPENAI_API_KEY",
            "timeout": 60,
            "max_tokens": 1200,
            "temperature": 0,
        },
    },
    "income": {
        "leads": {
            "keywords": ["qa", "test", "automation", "android", "mobile"],
            "max_per_source": 25,
            "sources": [],
        }
    },
    "jobs": [],
}


def _merge(base: dict, override: dict) -> dict:
    result = deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(path: str | Path | None = None) -> dict:
    config_path = Path(path) if path else ROOT / "config.yaml"
    if not config_path.exists():
        raise ConfigError(f"Config tidak ditemukan: {config_path}")
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"YAML tidak valid: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError("Config harus berupa object YAML.")

    cfg = _merge(DEFAULTS, raw)
    cfg["_root"] = str(ROOT)
    cfg["_config_path"] = str(config_path)
    validate_config(cfg)
    return cfg


def validate_config(cfg: dict) -> None:
    device = cfg.get("device") or {}
    if not str(device.get("serial", "")).strip():
        raise ConfigError("device.serial wajib diisi (contoh: 192.168.1.3:43197).")
    if float(device.get("timeout", 20)) <= 0:
        raise ConfigError("device.timeout harus > 0.")
    if cfg.get("planner", {}).get("mode") not in {"rule", "llm"}:
        raise ConfigError("planner.mode harus 'rule' atau 'llm'.")

    for key in ("screenshots", "reports", "runs", "artifacts", "workflows"):
        if not (cfg.get("paths") or {}).get(key):
            raise ConfigError(f"paths.{key} wajib diisi.")

    safety = cfg.get("safety") or {}
    for name in (
        "blocked_packages",
        "blocked_text_patterns",
        "blocked_domains",
        "blocked_shell_patterns",
        "confirm_actions",
    ):
        if not isinstance(safety.get(name, []), list):
            raise ConfigError(f"safety.{name} harus berupa list.")

    browser = cfg.get("browser") or {}
    if int(browser.get("cdp_port", 9222)) <= 0:
        raise ConfigError("browser.cdp_port harus > 0.")
    if float(browser.get("timeout", 30)) <= 0:
        raise ConfigError("browser.timeout harus > 0.")

    for section in ("files", "termux"):
        settings = cfg.get(section) or {}
        if not str(settings.get("work_dir", "")).strip().startswith("/"):
            raise ConfigError(f"{section}.work_dir harus path absolut di device.")

    opportunities = cfg.get("opportunities") or {}
    if not isinstance(opportunities.get("queries", []), list):
        raise ConfigError("opportunities.queries harus berupa list.")
    for source in opportunities.get("sources", []):
        if source not in {"freelancer", "upwork"}:
            raise ConfigError(
                f"opportunities.sources '{source}' tidak dikenal "
                "(pilih: freelancer, upwork)."
            )


def project_path(cfg: dict, *parts: str) -> Path:
    """Path relatif terhadap root proyek."""
    return Path(cfg["_root"]).joinpath(*parts)
