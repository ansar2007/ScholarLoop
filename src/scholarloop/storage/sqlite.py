"""SQLite-backed implementation of `LibraryStore`."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from scholarloop.schemas import LibraryEntry, Paper, PaperAnalysis
from scholarloop.storage.store import (
    _clean_str_list,
    _clean_text,
    canonicalize_paper_id,
    normalize_paper,
)

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS papers (
    paper_id TEXT PRIMARY KEY,
    raw_id TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'arxiv',
    title TEXT NOT NULL,
    authors_json TEXT NOT NULL DEFAULT '[]',
    abstract TEXT NOT NULL DEFAULT '',
    published TEXT,
    url TEXT NOT NULL,
    pdf_url TEXT,
    categories_json TEXT NOT NULL DEFAULT '[]',
    doi TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    analysis_json TEXT,
    saved_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_papers_saved_at ON papers (saved_at DESC);
CREATE INDEX IF NOT EXISTS idx_papers_source ON papers (source);
"""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_json_list(raw_json: Any) -> list[str]:
    if not raw_json:
        return []
    try:
        parsed = json.loads(raw_json)
    except (TypeError, json.JSONDecodeError):
        return []
    return _clean_str_list(parsed)


def _safe_parse_analysis(raw_json: Any) -> PaperAnalysis | None:
    if not raw_json:
        return None
    try:
        parsed = json.loads(raw_json)
        return PaperAnalysis.model_validate(parsed)
    except (TypeError, json.JSONDecodeError, ValidationError):
        return None


def _merge_tags(existing: list[str], incoming: list[str]) -> list[str]:
    return _clean_str_list([*existing, *incoming])


class SQLiteLibraryStore:
    """Local SQLite library store independent of LLM and UI layers."""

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

    def __enter__(self) -> SQLiteLibraryStore:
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

    def _row_to_entry(self, row: sqlite3.Row) -> LibraryEntry:
        paper_id = _clean_text(row["paper_id"]) or "unknown"
        source = _clean_text(row["source"]) or "arxiv"
        title = _clean_text(row["title"]) or f"Untitled Paper ({paper_id})"
        url = _clean_text(row["url"]) or paper_id
        published = _clean_text(row["published"]) or None
        pdf_url = _clean_text(row["pdf_url"]) or None
        doi = _clean_text(row["doi"]) or None
        saved_at = _clean_text(row["saved_at"]) or _utc_now_iso()

        paper = Paper(
            id=paper_id,
            source=source,
            title=title,
            authors=_safe_json_list(row["authors_json"]),
            abstract=_clean_text(row["abstract"]),
            published=published,
            url=url,
            pdf_url=pdf_url,
            categories=_safe_json_list(row["categories_json"]),
            doi=doi,
        )
        return LibraryEntry(
            paper=paper,
            analysis=_safe_parse_analysis(row["analysis_json"]),
            tags=_safe_json_list(row["tags_json"]),
            saved_at=saved_at,
        )

    def save_paper(
        self,
        paper: Paper | Mapping[str, Any],
        analysis: PaperAnalysis | None = None,
        tags: list[str] | None = None,
    ) -> LibraryEntry:
        """Insert or update a paper, deduplicating on its stable canonical identifier."""
        raw_id = (
            paper.id
            if isinstance(paper, Paper)
            else _clean_text(paper.get("id")) or _clean_text(paper.get("url"))
        )
        explicit_url = (
            paper.url
            if isinstance(paper, Paper)
            else _clean_text(paper.get("url"))
        )
        normalized = normalize_paper(paper)
        incoming_tags = _clean_str_list(tags)
        now = _utc_now_iso()

        with self._connection() as conn:
            existing_row = conn.execute(
                "SELECT * FROM papers WHERE paper_id = ?",
                (normalized.id,),
            ).fetchone()

            if existing_row is not None:
                existing = self._row_to_entry(existing_row)
                merged_authors = normalized.authors or existing.paper.authors
                merged_categories = normalized.categories or existing.paper.categories
                merged_abstract = normalized.abstract or existing.paper.abstract
                merged_published = normalized.published or existing.paper.published
                merged_url = explicit_url or existing.paper.url or normalized.url
                merged_pdf = normalized.pdf_url or existing.paper.pdf_url
                merged_doi = normalized.doi or existing.paper.doi
                merged_title = (
                    existing.paper.title
                    if normalized.title.startswith("Untitled Paper (") and not existing.paper.title.startswith("Untitled Paper (")
                    else normalized.title
                )
                merged_tags = _merge_tags(existing.tags, incoming_tags)
                final_analysis = analysis if analysis is not None else existing.analysis
                saved_at = existing.saved_at
            else:
                merged_authors = normalized.authors
                merged_categories = normalized.categories
                merged_abstract = normalized.abstract
                merged_published = normalized.published
                merged_url = normalized.url
                merged_pdf = normalized.pdf_url
                merged_doi = normalized.doi
                merged_title = normalized.title
                merged_tags = incoming_tags
                final_analysis = analysis
                saved_at = now

            analysis_json = (
                final_analysis.model_dump_json() if final_analysis is not None else None
            )

            conn.execute(
                """
                INSERT INTO papers (
                    paper_id, raw_id, source, title, authors_json, abstract,
                    published, url, pdf_url, categories_json, doi,
                    tags_json, analysis_json, saved_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(paper_id) DO UPDATE SET
                    raw_id = excluded.raw_id,
                    source = excluded.source,
                    title = excluded.title,
                    authors_json = excluded.authors_json,
                    abstract = excluded.abstract,
                    published = excluded.published,
                    url = excluded.url,
                    pdf_url = excluded.pdf_url,
                    categories_json = excluded.categories_json,
                    doi = excluded.doi,
                    tags_json = excluded.tags_json,
                    analysis_json = excluded.analysis_json,
                    updated_at = excluded.updated_at
                """,
                (
                    normalized.id,
                    raw_id or normalized.id,
                    normalized.source,
                    merged_title,
                    json.dumps(merged_authors),
                    merged_abstract,
                    merged_published,
                    merged_url,
                    merged_pdf,
                    json.dumps(merged_categories),
                    merged_doi,
                    json.dumps(merged_tags),
                    analysis_json,
                    saved_at,
                    now,
                ),
            )

            saved_row = conn.execute(
                "SELECT * FROM papers WHERE paper_id = ?",
                (normalized.id,),
            ).fetchone()

        return self._row_to_entry(saved_row)

    def get_paper(self, paper_id: str) -> LibraryEntry | None:
        """Retrieve a saved paper by canonical or versioned arXiv identifier."""
        cleaned = _clean_text(paper_id)
        if not cleaned:
            return None

        try:
            canonical = canonicalize_paper_id(cleaned)
        except ValueError:
            return None

        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM papers WHERE paper_id = ? OR raw_id = ?",
                (canonical, cleaned),
            ).fetchone()

        return self._row_to_entry(row) if row is not None else None

    def list_papers(
        self,
        tag: str | None = None,
        limit: int | None = None,
    ) -> list[LibraryEntry]:
        """List saved papers newest-first, with optional case-insensitive tag filtering."""
        target_tag = _clean_text(tag).casefold() if tag is not None else ""

        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM papers ORDER BY saved_at DESC, rowid DESC"
            ).fetchall()

        entries: list[LibraryEntry] = []
        for row in rows:
            entry = self._row_to_entry(row)
            if target_tag:
                entry_tags = {t.casefold() for t in entry.tags}
                if target_tag not in entry_tags:
                    continue
            entries.append(entry)
            if limit is not None and limit > 0 and len(entries) >= limit:
                break

        return entries

    def delete_paper(self, paper_id: str) -> bool:
        """Delete a paper by canonical or raw ID."""
        cleaned = _clean_text(paper_id)
        if not cleaned:
            return False
        canonical = canonicalize_paper_id(cleaned)

        with self._connection() as conn:
            cursor = conn.execute(
                "DELETE FROM papers WHERE paper_id = ? OR raw_id = ?",
                (canonical, cleaned),
            )
            return cursor.rowcount > 0

    def update_paper(
        self,
        paper_id: str,
        *,
        title: str | None = None,
        authors: list[str] | None = None,
        abstract: str | None = None,
        published: str | None = None,
        url: str | None = None,
        pdf_url: str | None = None,
        categories: list[str] | None = None,
        doi: str | None = None,
        tags: list[str] | None = None,
        add_tags: list[str] | None = None,
        remove_tags: list[str] | None = None,
    ) -> LibraryEntry | None:
        """Update metadata and/or tags for an existing paper while preserving analysis."""
        cleaned_id = _clean_text(paper_id)
        if not cleaned_id:
            return None

        try:
            canonical = canonicalize_paper_id(cleaned_id)
        except ValueError:
            return None

        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM papers WHERE paper_id = ? OR raw_id = ?",
                (canonical, cleaned_id),
            ).fetchone()
            if row is None:
                return None

            existing = self._row_to_entry(row)

            if title is not None:
                next_title = _clean_text(title)
                if not next_title:
                    raise ValueError("Paper title must not be empty.")
            else:
                next_title = existing.paper.title

            next_authors = _clean_str_list(authors) if authors is not None else existing.paper.authors
            next_abstract = _clean_text(abstract) if abstract is not None else existing.paper.abstract
            next_published = (
                (_clean_text(published) or None) if published is not None else existing.paper.published
            )
            if url is not None:
                next_url = _clean_text(url)
                if not next_url:
                    raise ValueError("Paper URL must not be empty.")
            else:
                next_url = existing.paper.url

            next_pdf = (_clean_text(pdf_url) or None) if pdf_url is not None else existing.paper.pdf_url
            next_categories = (
                _clean_str_list(categories) if categories is not None else existing.paper.categories
            )
            next_doi = (_clean_text(doi) or None) if doi is not None else existing.paper.doi

            next_tags = _clean_str_list(tags) if tags is not None else list(existing.tags)
            if add_tags:
                next_tags = _merge_tags(next_tags, _clean_str_list(add_tags))
            if remove_tags:
                to_remove = {t.casefold() for t in _clean_str_list(remove_tags)}
                next_tags = [t for t in next_tags if t.casefold() not in to_remove]

            now = _utc_now_iso()
            conn.execute(
                """
                UPDATE papers
                SET title = ?,
                    authors_json = ?,
                    abstract = ?,
                    published = ?,
                    url = ?,
                    pdf_url = ?,
                    categories_json = ?,
                    doi = ?,
                    tags_json = ?,
                    updated_at = ?
                WHERE paper_id = ?
                """,
                (
                    next_title,
                    json.dumps(next_authors),
                    next_abstract,
                    next_published,
                    next_url,
                    next_pdf,
                    json.dumps(next_categories),
                    next_doi,
                    json.dumps(next_tags),
                    now,
                    existing.paper.id,
                ),
            )
            updated_row = conn.execute(
                "SELECT * FROM papers WHERE paper_id = ?",
                (existing.paper.id,),
            ).fetchone()

        return self._row_to_entry(updated_row)

    def list_tags(self) -> list[str]:
        """Return sorted unique tags across all saved papers."""
        with self._connection() as conn:
            rows = conn.execute("SELECT tags_json FROM papers").fetchall()

        by_fold: dict[str, str] = {}
        for row in rows:
            for tag in _safe_json_list(row["tags_json"]):
                key = tag.casefold()
                if key not in by_fold:
                    by_fold[key] = tag
        return sorted(by_fold.values(), key=str.casefold)

    def count_papers(self) -> int:
        """Return the count of stored papers."""
        with self._connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM papers").fetchone()
            return int(row["cnt"]) if row is not None else 0
