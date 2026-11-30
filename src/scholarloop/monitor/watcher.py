"""Research monitoring logic integrating arXiv discovery and duplicate suppression."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Protocol

from pydantic import BaseModel, Field

from scholarloop.discovery.arxiv import search_arxiv
from scholarloop.monitor.store import WatchStore, make_topic_id
from scholarloop.schemas import Paper, WatchTopic
from scholarloop.storage.store import LibraryStore, canonicalize_paper_id

DiscoveryFn = Callable[[str, int], list[Paper]]


class TopicWatcher(Protocol):
    """Contract for monitoring research topics for newly published papers."""

    def check_topic(self, topic: WatchTopic) -> WatchCheckResult:
        """Return a WatchCheckResult for `topic`, including only unseen papers."""
        ...


class WatchCheckResult(BaseModel):
    """Structured result of checking a single monitored research topic."""

    topic: WatchTopic
    new_papers: list[Paper] = Field(default_factory=list)
    total_fetched: int = Field(default=0, ge=0)
    checked_at: str = Field(..., min_length=1)
    error: str | None = Field(default=None)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical_seen_set(seen_ids: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for pid in seen_ids:
        try:
            canonical = canonicalize_paper_id(pid)
        except ValueError:
            canonical = pid.strip()
        if canonical and canonical not in seen:
            seen.add(canonical)
            result.append(canonical)
    return result


class ResearchMonitor:
    """Monitors saved topics/interests against discovery while suppressing duplicates."""

    def __init__(
        self,
        watch_store: WatchStore,
        search_fn: DiscoveryFn | None = None,
        timeout: float = 15.0,
    ) -> None:
        self._store = watch_store
        self._search_fn: DiscoveryFn = search_fn or (
            lambda query, max_results: search_arxiv(
                query=query,
                max_results=max_results,
                timeout=timeout,
            )
        )

    def add_topic(
        self,
        topic: str,
        query: str | None = None,
        topic_id: str | None = None,
    ) -> WatchTopic:
        """Create or update a monitored research topic."""
        cleaned_topic = " ".join(topic.split())
        if not cleaned_topic:
            raise ValueError("Topic name must not be empty.")
        cleaned_query = " ".join((query if query is not None else cleaned_topic).split())
        if not cleaned_query:
            raise ValueError("Monitor search query must not be empty.")

        resolved_id = (topic_id or "").strip() or make_topic_id(cleaned_topic)
        existing = self._store.get_topic(resolved_id)
        watch_topic = WatchTopic(
            id=resolved_id,
            topic=cleaned_topic,
            query=cleaned_query,
            last_checked=existing.last_checked if existing else None,
            seen_paper_ids=existing.seen_paper_ids if existing else [],
        )
        return self._store.save_topic(watch_topic)

    def get_topic(self, topic_id: str) -> WatchTopic | None:
        """Fetch a monitored topic by ID."""
        return self._store.get_topic(topic_id)

    def list_topics(self) -> list[WatchTopic]:
        """List all monitored topics."""
        return self._store.list_topics()

    def remove_topic(self, topic_id: str) -> bool:
        """Remove a monitored topic by ID."""
        return self._store.delete_topic(topic_id)

    def sync_topics_from_library(
        self,
        library_store: LibraryStore,
        limit: int = 10,
    ) -> list[WatchTopic]:
        """Register watch topics from tags on saved library papers."""
        entries = library_store.list_papers()
        discovered_tags: list[str] = []
        seen_tags: set[str] = set()

        for entry in entries:
            for tag in entry.tags:
                cleaned = " ".join(tag.split())
                if cleaned and cleaned.casefold() not in seen_tags:
                    seen_tags.add(cleaned.casefold())
                    discovered_tags.append(cleaned)
                    if len(discovered_tags) >= max(1, limit):
                        break
            if len(discovered_tags) >= max(1, limit):
                break

        return [self.add_topic(topic=tag, query=tag) for tag in discovered_tags]

    def check_topic(
        self,
        topic: WatchTopic | str,
        max_results: int = 10,
    ) -> WatchCheckResult:
        """Check one topic for unseen papers and persist updated seen IDs."""
        if isinstance(topic, str):
            resolved = self._store.get_topic(topic)
            if resolved is None:
                raise ValueError(f"Watch topic '{topic}' was not found.")
        else:
            resolved = self._store.get_topic(topic.id) or topic

        clamped_max = max(1, min(max_results, 50))
        fetched = self._search_fn(resolved.query, clamped_max)
        now = _utc_now_iso()

        ordered_seen = _canonical_seen_set(resolved.seen_paper_ids)
        seen_set = set(ordered_seen)
        new_papers: list[Paper] = []

        for paper in fetched:
            canonical_id = canonicalize_paper_id(paper.id, source=paper.source)
            if canonical_id in seen_set:
                continue
            seen_set.add(canonical_id)
            ordered_seen.append(canonical_id)
            normalized_paper = (
                paper if paper.id == canonical_id else paper.model_copy(update={"id": canonical_id})
            )
            new_papers.append(normalized_paper)

        updated_topic = self._store.save_topic(
            WatchTopic(
                id=resolved.id,
                topic=resolved.topic,
                query=resolved.query,
                last_checked=now,
                seen_paper_ids=ordered_seen,
            )
        )
        return WatchCheckResult(
            topic=updated_topic,
            new_papers=new_papers,
            total_fetched=len(fetched),
            checked_at=now,
        )

    def check_all_topics(self, max_results: int = 10) -> list[WatchCheckResult]:
        """Check every monitored topic, isolating failures per topic."""
        results: list[WatchCheckResult] = []
        for topic in self._store.list_topics():
            try:
                results.append(self.check_topic(topic, max_results=max_results))
            except Exception as exc:  # noqa: BLE001 — isolate per-topic network/discovery errors
                results.append(
                    WatchCheckResult(
                        topic=topic,
                        new_papers=[],
                        total_fetched=0,
                        checked_at=_utc_now_iso(),
                        error=str(exc),
                    )
                )
        return results
