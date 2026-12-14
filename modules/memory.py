"""Memory SQLite: run history, step checkpoint, selector cache, leads."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _lead_id(url: str, title: str) -> str:
    raw = (url or title or "").strip().lower()
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]


class Memory:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False, timeout=30)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=NORMAL")
            self._init_schema()

    @classmethod
    def from_config(cls, cfg: dict) -> "Memory":
        root = Path(cfg.get("_root") or Path.cwd())
        db_path = (cfg.get("agent") or {}).get("db_path", "runs/agent.db")
        return cls(root / db_path)

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                goal TEXT,
                workflow TEXT,
                status TEXT,
                started_at TEXT,
                finished_at TEXT,
                device_serial TEXT,
                meta_json TEXT
            );
            CREATE TABLE IF NOT EXISTS steps (
                run_id TEXT,
                idx INTEGER,
                name TEXT,
                action TEXT,
                status TEXT,
                detail TEXT,
                started_at TEXT,
                duration_ms INTEGER,
                evidence_json TEXT,
                PRIMARY KEY (run_id, idx)
            );
            CREATE TABLE IF NOT EXISTS selectors (
                app TEXT,
                name TEXT,
                selector_json TEXT,
                success_count INTEGER DEFAULT 0,
                fail_count INTEGER DEFAULT 0,
                last_used TEXT,
                PRIMARY KEY (app, name)
            );
            CREATE TABLE IF NOT EXISTS leads (
                id TEXT PRIMARY KEY,
                source TEXT,
                title TEXT,
                url TEXT,
                tags TEXT,
                company TEXT,
                found_at TEXT,
                status TEXT DEFAULT 'new',
                notes TEXT,
                score INTEGER DEFAULT 0,
                snippet TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS kv (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_runs_started ON runs(started_at);
            CREATE INDEX IF NOT EXISTS idx_leads_found ON leads(found_at);
            """
        )
        # Migrasi ringan untuk DB lama yang belum punya kolom score.
        columns = {
            row[1] for row in self._conn.execute("PRAGMA table_info(leads)").fetchall()
        }
        if "score" not in columns:
            self._conn.execute("ALTER TABLE leads ADD COLUMN score INTEGER DEFAULT 0")
        if "snippet" not in columns:
            self._conn.execute(
                "ALTER TABLE leads ADD COLUMN snippet TEXT DEFAULT ''"
            )
        self._conn.commit()

    # --------------------------------------------------------------------- runs
    def start_run(
        self,
        run_id: str,
        goal: str = "",
        workflow: str = "",
        device_serial: str = "",
        meta: dict | None = None,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO runs (id, goal, workflow, status, started_at, device_serial, meta_json)
                VALUES (?, ?, ?, 'RUNNING', ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    goal=excluded.goal,
                    workflow=excluded.workflow,
                    status='RUNNING',
                    started_at=excluded.started_at,
                    device_serial=excluded.device_serial,
                    meta_json=excluded.meta_json
                """,
                (
                    run_id,
                    goal,
                    workflow,
                    _now(),
                    device_serial,
                    json.dumps(meta or {}, ensure_ascii=False),
                ),
            )
            self._conn.commit()

    def record_step(
        self,
        run_id: str,
        idx: int,
        name: str,
        action: str,
        status: str,
        detail: str = "",
        duration_ms: int = 0,
        evidence: list[str] | None = None,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO steps
                    (run_id, idx, name, action, status, detail, started_at, duration_ms, evidence_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id, idx) DO UPDATE SET
                    name=excluded.name,
                    action=excluded.action,
                    status=excluded.status,
                    detail=excluded.detail,
                    duration_ms=excluded.duration_ms,
                    evidence_json=excluded.evidence_json
                """,
                (
                    run_id,
                    idx,
                    name,
                    action,
                    status,
                    detail,
                    _now(),
                    duration_ms,
                    json.dumps(evidence or [], ensure_ascii=False),
                ),
            )
            self._conn.commit()

    def finish_run(self, run_id: str, status: str, meta: dict | None = None) -> None:
        with self._lock:
            if meta is not None:
                self._conn.execute(
                    "UPDATE runs SET status=?, finished_at=?, meta_json=? WHERE id=?",
                    (status, _now(), json.dumps(meta, ensure_ascii=False), run_id),
                )
            else:
                self._conn.execute(
                    "UPDATE runs SET status=?, finished_at=? WHERE id=?",
                    (status, _now(), run_id),
                )
            self._conn.commit()

    def completed_steps(self, run_id: str) -> set[int]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT idx FROM steps WHERE run_id=? AND status='PASS'", (run_id,)
            ).fetchall()
        return {int(row["idx"]) for row in rows}

    def recent_runs(self, limit: int = 10) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM runs ORDER BY started_at DESC LIMIT ?", (limit,)
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            try:
                item["meta"] = json.loads(item.pop("meta_json") or "{}")
            except json.JSONDecodeError:
                item["meta"] = {}
            result.append(item)
        return result

    # ---------------------------------------------------------------- selectors
    def record_selector(
        self, app: str, name: str, selector: dict, success: bool
    ) -> None:
        column = "success_count" if success else "fail_count"
        with self._lock:
            self._conn.execute(
                f"""
                INSERT INTO selectors (app, name, selector_json, {column}, last_used)
                VALUES (?, ?, ?, 1, ?)
                ON CONFLICT(app, name) DO UPDATE SET
                    selector_json=excluded.selector_json,
                    {column}={column}+1,
                    last_used=excluded.last_used
                """,
                (app, name, json.dumps(selector, ensure_ascii=False), _now()),
            )
            self._conn.commit()

    def get_selector(self, app: str, name: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM selectors WHERE app=? AND name=?", (app, name)
            ).fetchone()
        return dict(row) if row else None

    # -------------------------------------------------------------------- leads
    def add_lead(
        self,
        source: str,
        title: str,
        url: str,
        tags: list[str] | None = None,
        company: str = "",
        score: int = 0,
        snippet: str = "",
    ) -> bool:
        lead_id = _lead_id(url, title)
        with self._lock:
            cursor = self._conn.execute(
                """
                INSERT OR IGNORE INTO leads
                    (id, source, title, url, tags, company, found_at, status, notes, score, snippet)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'new', '', ?, ?)
                """,
                (
                    lead_id,
                    source,
                    title,
                    url,
                    json.dumps(tags or [], ensure_ascii=False),
                    company,
                    _now(),
                    int(score),
                    snippet,
                ),
            )
            self._conn.commit()
            return cursor.rowcount > 0

    def list_leads(self, status: str | None = None, limit: int = 50) -> list[dict]:
        query = "SELECT * FROM leads"
        params: list[Any] = []
        if status:
            query += " WHERE status=?"
            params.append(status)
        query += " ORDER BY score DESC, found_at DESC LIMIT ?"
        params.append(limit)
        with self._lock:
            rows = self._conn.execute(query, params).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            try:
                item["tags"] = json.loads(item.pop("tags") or "[]")
            except json.JSONDecodeError:
                item["tags"] = []
            result.append(item)
        return result

    def count_leads(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM leads").fetchone()
        return int(row["n"])

    def mark_lead(self, lead_id: str, status: str, notes: str = "") -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE leads SET status=?, notes=? WHERE id=?",
                (status, notes, lead_id),
            )
            self._conn.commit()

    # ----------------------------------------------------------------------- kv
    def set_state(self, key: str, value: Any) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO kv (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value, ensure_ascii=False)),
            )
            self._conn.commit()

    def get_state(self, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        if not row:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return default

    def close(self) -> None:
        with self._lock:
            self._conn.close()
