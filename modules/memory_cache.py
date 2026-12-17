"""
Self-Healing Execution Cache (SQLite/JSON):
- Cache successful selector/coordinate per `step_id` from YAML
- On self-healing failure → save fixed selector to cache
- Next run: direct cache lookup (zero-token fast path)
"""
from __future__ import annotations

import aiosqlite
import json
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Optional

from modules.config import load_config


@dataclass
class CachedSelector:
    """Cached selector/coordinate for a step."""
    step_id: str
    package: str
    element_id: str
    selector: str
    coordinates: tuple[int, int] | None = None
    success_count: int = 0
    failure_count: int = 0
    last_used: float = 0.0
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_dict(self) -> dict:
        return {
            "step_id": self.step_id,
            "package": self.package,
            "element_id": self.element_id,
            "selector": self.selector,
            "coordinates": self.coordinates,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "last_used": self.last_used,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CachedSelector":
        return cls(
            step_id=data["step_id"],
            package=data["package"],
            element_id=data["element_id"],
            selector=data["selector"],
            coordinates=data.get("coordinates"),
            success_count=data.get("success_count", 0),
            failure_count=data.get("failure_count", 0),
            last_used=data.get("last_used", 0.0),
            created_at=data.get("created_at", time.time()),
            updated_at=data.get("updated_at", time.time()),
        )


class SelectorCache:
    """
    SQLite-based cache for self-healing selector/coordinate caching.
    
    Caches successful selectors/coordinates per step_id from YAML profile.
    On self-healing failure → saves fixed selector to cache.
    Next run: direct cache lookup (zero-token fast path).
    """
    
    def __init__(self, db_path: str | None = None):
        settings = load_config()
        self.db_path = Path("selector_cache.sqlite")
        self._db = None
        self._initialized = False

    async def _init_db(self):
        """Initialize database schema."""
        if self._initialized:
            return
        self._db = await aiosqlite.connect(self.db_path)
        await self._db.execute("""
            CREATE TABLE IF NOT EXISTS selector_cache (
                step_id TEXT NOT NULL,
                package TEXT NOT NULL,
                element_id TEXT NOT NULL,
                selector TEXT NOT NULL,
                coordinates TEXT,  -- JSON: [x, y]
                success_count INTEGER DEFAULT 0,
                failure_count INTEGER DEFAULT 0,
                last_used REAL DEFAULT 0,
                created_at REAL DEFAULT 0,
                updated_at REAL DEFAULT 0,
                PRIMARY KEY (step_id, package, element_id)
            )
        """)
        await self._db.execute("""
            CREATE INDEX IF NOT EXISTS idx_selector_cache_lookup
            ON selector_cache (step_id, package, element_id)
        """)
        await self._db.commit()
        self._initialized = True

    async def close(self):
        if self._db:
            await self._db.close()
            self._db = None
            self._initialized = False

    async def __aenter__(self):
        await self._ensure_init()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def _ensure_init(self):
        if not self._initialized:
            await self._init_db()

    async def get_cached_selector(self, step_id: str, package: str, element_id: str) -> Optional[dict]:
        """Get cached selector for a step (fast path - zero LLM calls)."""
        await self._ensure_init()
        cursor = await self._db.execute(
            """SELECT selector, coordinates, success_count, failure_count, last_used
               FROM selector_cache
               WHERE step_id = ? AND package = ? AND element_id = ?
               AND success_count > failure_count
               ORDER BY success_count DESC LIMIT 1""",
            (step_id, package, element_id)
        )
        row = await cursor.fetchone()
        if row:
            return {
                "selector": row[0],
                "coordinates": json.loads(row[1]) if row[1] else None,
                "success_count": row[2],
                "failure_count": row[4],
                "last_used": row[4],
            }
        return None

    async def record_success(self, step_id: str, package: str, element_id: str, 
                             selector: str, coordinates: tuple[int, int] | None = None):
        """Record successful selector usage."""
        await self._ensure_init()
        now = time.time()
        coords_json = json.dumps(list(coordinates)) if coordinates else None
        
        await self._db.execute(
            """INSERT OR REPLACE INTO selector_cache 
               (step_id, package, element_id, selector, coordinates, 
                success_count, failure_count, last_used, updated_at, created_at)
               VALUES (?, ?, ?, ?, ?, 
                       COALESCE((SELECT success_count FROM selector_cache 
                                 WHERE step_id=? AND package=? AND element_id=?), 0) + 1,
                       0, ?, ?, ?)""",
            (step_id, package, element_id, selector, 
             json.dumps(list(coordinates)) if coordinates else None,
             step_id, package, element_id,
             time.time(), time.time(), time.time())
        )
        await self._db.commit()

    async def record_failure(self, step_id: str, package: str, element_id: str, 
                             selector: str):
        """Record failed selector attempt."""
        await self._ensure_init()
        now = time.time()
        await self._db.execute(
            """INSERT INTO selector_cache (step_id, package, element_id, selector, 
                 coordinates, success_count, failure_count, last_used, created_at, updated_at)
               VALUES (?, ?, ?, ?, NULL, 0, 1, ?, ?, ?)
               ON CONFLICT(step_id, package, element_id) DO UPDATE SET
                 failure_count = failure_count + 1,
                 last_used = excluded.last_used,
                 updated_at = excluded.updated_at""",
            (step_id, package, element_id, selector, time.time(), time.time(), time.time())
        )
        await self._db.commit()

    async def get_cached_selector(self, step_id: str, package: str, element_id: str) -> Optional[dict]:
        """Get cached selector for a step (fast path - zero LLM calls)."""
        await self._ensure_init()
        cursor = await self._db.execute(
            """SELECT selector, coordinates, success_count 
               FROM selector_cache
               WHERE step_id = ? AND package = ? AND element_id = ? 
               AND success_count > failure_count
               ORDER BY success_count DESC LIMIT 1""",
            (step_id, package, element_id)
        )
        row = await cursor.fetchone()
        if row:
            return {
                "selector": row[0],
                "coordinates": json.loads(row[1]) if row[1] else None,
                "success_count": row[2],
                "from_cache": True
            }
        return None

    async def record_success(self, step_id: str, package: str, element_id: str, 
                             selector: str, coordinates: tuple[int, int] | None = None):
        """Record successful selector usage."""
        await self._ensure_init()
        now = time.time()
        coords_json = json.dumps(list(coordinates)) if coordinates else None
        await self._db.execute(
            """INSERT OR REPLACE INTO selector_cache 
               (step_id, package, element_id, selector, coordinates, 
                success_count, failure_count, last_used, updated_at, created_at)
               VALUES (?, ?, ?, ?, ?, 
                       COALESCE((SELECT success_count FROM selector_cache 
                                 WHERE step_id=? AND package=? AND element_id=?), 0) + 1,
                       0, ?, ?, ?)""",
            (step_id, package, element_id, selector, coords_json,
             step_id, package, element_id,
             time.time(), time.time(), time.time())
        )
        await self._db.commit()

    async def record_failure(self, step_id: str, package: str, element_id: str, 
                             selector: str):
        """Record failed selector attempt."""
        await self._ensure_init()
        now = time.time()
        await self._db.execute(
            """INSERT INTO selector_cache (step_id, package, element_id, selector, 
                 coordinates, success_count, failure_count, last_used, created_at, updated_at)
               VALUES (?, ?, ?, ?, NULL, 0, 1, ?, ?, ?)
               ON CONFLICT(step_id, package, element_id) DO UPDATE SET
                 failure_count = failure_count + 1,
                 last_used = excluded.last_used,
                 updated_at = excluded.updated_at""",
            (step_id, package, element_id, selector, time.time(), time.time(), time.time())
        )
        await self._db.commit()

    async def get_fallback_selectors(self, step_id: str, package: str, element_id: str) -> list[str]:
        """Get fallback selectors ordered by success rate."""
        await self._ensure_init()
        cursor = await self._db.execute(
            """SELECT selector, success_count, failure_count
               FROM selector_cache
               WHERE step_id = ? AND package = ? AND element_id = ?
               ORDER BY success_count DESC, failure_count ASC
               LIMIT 5""",
            (step_id, package, element_id)
        )
        rows = await cursor.fetchall()
        return [row[0] for row in rows]

    async def get_stats(self) -> dict:
        """Get cache statistics."""
        await self._ensure_init()
        cursor = await self._db.execute(
            """SELECT COUNT(*), 
                    SUM(success_count), SUM(failure_count),
                    AVG(success_count) 
               FROM selector_cache"""
        )
        row = await cursor.fetchone()
        return {
            "total_entries": row[0] or 0,
            "total_success": row[1] or 0,
            "total_failures": row[2] or 0,
            "avg_success_rate": row[3] or 0,
        }

    async def cleanup_old_entries(self, ttl_days: int = 30):
        """Remove old cache entries."""
        await self._ensure_init()
        cutoff = time.time() - (ttl_days * 86400)
        await self._db.execute(
            "DELETE FROM selector_cache WHERE last_used < ?",
            (time.time() - (30 * 86400),)
        )
        await self._db.commit()

    async def close(self):
        if self._db:
            await self._db.close()
            self._db = None
            self._initialized = False

    async def __aenter__(self):
        await self._ensure_init()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


# Singleton instance for global access
_selector_cache: Optional["SelectorCache"] = None

async def get_selector_cache() -> "SelectorCache":
    """Get or create global selector cache instance."""
    global _selector_cache
    if _selector_cache is None:
        _selector_cache = SelectorCache()
        await _selector_cache._ensure_init()
    return _selector_cache

async def close_selector_cache():
    global _selector_cache
    if _selector_cache:
        await _selector_cache.close()
        _selector_cache = None
