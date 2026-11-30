"""Persistence interface and SQLite store for monitored research topics."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from scholarloop.schemas import WatchTopic
from scholarloop.storage.store import canonicalize_paper_id

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS watch_topics (
    topic_id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    query TEXT NOT NULL,
    last_checked TEXT,
    seen_paper_ids_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_watch_topics_updated_at ON watch_topics (updated_at DESC);
"""

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_topic_id(topic: str) -> str:
    """Build a deterministic topic identifier from a human-readable topic label."""
    cleaned = " ".join(topic.split())
    if not cleaned:
        raise ValueError("Watch topic must not be empty.")
    slug = _SLUG_RE.sub("-", cleaned.lower()).strip("-")
    return f"topic:{slug or 'custom'}"


def _safe_seen_ids(raw_json: Any) -> list[str]:
    if not raw_json:
        return []
    try:
        parsed = json.loads(raw_json)
    except (TypeError, json.JSONDecodeError):
        return []
    if not isinstance(parsed, list):
        return []

    seen: set[str] = set()
    result: list[str] = []
    for item in parsed:
        if not isinstance(item, str) or not item.strip():
            continue
        try:
            canonical = canonicalize_paper_id(item)
        except ValueError:
            canonical = item.strip()
        if canonical not in seen:
            seen.add(canonical)
            result.append(canonical)
    return result


class WatchStore(Protocol):
    """Contract for persisting and retrieving monitored `WatchTopic` records."""

    def save_topic(self, topic: WatchTopic) -> WatchTopic:
        """Insert or update a monitored topic, preserving seen history on conflict."""
        ...

    def get_topic(self, topic_id: str) -> WatchTopic | None:
        """Retrieve a monitored topic by ID."""
        ...

    def list_topics(self) -> list[WatchTopic]:
        """List all monitored topics."""
        ...

    def delete_topic(self, topic_id: str) -> bool:
        """Delete a monitored topic by ID; return True if removed."""
        ...


class SQLiteWatchStore:
    """SQLite-backed store for `WatchTopic` state, independent of paper storage."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_target = str(db_path)
        self._is_memory = self._db_target == ":memory:"
        self._memory_conn: sqlite3.Connection | None = None

        if not self._is_memory:
            Path(self._db_target).parent.mkdir(parents=True, exist_ok=True)
        else:
            self._memory_conn = sqlite3.connect(":memory:")
            self._memory_conn.row_factory = sqlite3.Row

        self._init_schema()

    def __enter__(self) -> SQLiteWatchStore:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def close(self) -> None:
        """Close any persistent in-memory connection."""
        if self._memory_conn is not None:
            self._memory_conn.close()
            self._memory_conn = None

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        if self._is_memory:
            if self._memory_conn is None:
                self._memory_conn = sqlite3.connect(":memory:")
                self._memory_conn.row_factory = sqlite3.Row
            try:
                yield self._memory_conn
                self._memory_conn.commit()
            except Exception:
                self._memory_conn.rollback()
                raise
            return

        conn = sqlite3.connect(self._db_target)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connection() as conn:
            conn.executescript(_SCHEMA_SQL)

    def _row_to_topic(self, row: sqlite3.Row) -> WatchTopic:
        return WatchTopic(
            id=row["topic_id"],
            topic=row["topic"],
            query=row["query"],
            last_checked=row["last_checked"],
            seen_paper_ids=_safe_seen_ids(row["seen_paper_ids_json"]),
        )

    def save_topic(self, topic: WatchTopic) -> WatchTopic:
        """Persist a `WatchTopic`, merging seen IDs if the topic already exists."""
        now = _utc_now_iso()
        with self._connection() as conn:
            existing_row = conn.execute(
                "SELECT * FROM watch_topics WHERE topic_id = ?",
                (topic.id,),
            ).fetchone()

            if existing_row is not None:
                existing = self._row_to_topic(existing_row)
                merged_seen = list(dict.fromkeys([*existing.seen_paper_ids, *topic.seen_paper_ids]))
                last_checked = topic.last_checked or existing.last_checked
                created_at = existing_row["created_at"]
            else:
                merged_seen = list(dict.fromkeys(topic.seen_paper_ids))
                last_checked = topic.last_checked
                created_at = now

            conn.execute(
                """
                INSERT INTO watch_topics (
                    topic_id, topic, query, last_checked, seen_paper_ids_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(topic_id) DO UPDATE SET
                    topic = excluded.topic,
                    query = excluded.query,
                    last_checked = excluded.last_checked,
                    seen_paper_ids_json = excluded.seen_paper_ids_json,
                    updated_at = excluded.updated_at
                """,
                (
                    topic.id,
                    " ".join(topic.topic.split()),
                    " ".join(topic.query.split()),
                    last_checked,
                    json.dumps(merged_seen),
                    created_at,
                    now,
                ),
            )

            saved_row = conn.execute(
                "SELECT * FROM watch_topics WHERE topic_id = ?",
                (topic.id,),
            ).fetchone()

        return self._row_to_topic(saved_row)

    def get_topic(self, topic_id: str) -> WatchTopic | None:
        """Retrieve a monitored topic by ID."""
        cleaned = topic_id.strip()
        if not cleaned:
            return None
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM watch_topics WHERE topic_id = ?",
                (cleaned,),
            ).fetchone()
        return self._row_to_topic(row) if row is not None else None

    def list_topics(self) -> list[WatchTopic]:
        """List all monitored topics sorted by most recently updated."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM watch_topics ORDER BY updated_at DESC, rowid DESC"
            ).fetchall()
        return [self._row_to_topic(row) for row in rows]

    def delete_topic(self, topic_id: str) -> bool:
        """Delete a monitored topic by ID."""
        cleaned = topic_id.strip()
        if not cleaned:
            return False
        with self._connection() as conn:
            cursor = conn.execute(
                "DELETE FROM watch_topics WHERE topic_id = ?",
                (cleaned,),
            )
            return cursor.rowcount > 0
