"""Storage module interface and metadata normalization helpers."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Protocol
from urllib.parse import urlparse

from scholarloop.schemas import LibraryEntry, Paper, PaperAnalysis

_ARXIV_VERSION_SUFFIX = re.compile(r"v\d+$", re.IGNORECASE)
_ARXIV_NEW_ID = re.compile(r"^\d{4}\.\d{4,5}(?:v\d+)?$", re.IGNORECASE)
_ARXIV_OLD_ID = re.compile(r"^[a-z-]+(?:\.[a-z-]+)?/\d{7}(?:v\d+)?$", re.IGNORECASE)


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split())


def _clean_str_list(values: Any) -> list[str]:
    if values is None:
        return []
    if isinstance(values, str):
        items = [part.strip() for part in values.split(",")]
    elif isinstance(values, (list, tuple, set)):
        items = [_clean_text(item) for item in values]
    else:
        return []

    seen: set[str] = set()
    cleaned: list[str] = []
    for item in items:
        if not item:
            continue
        key = item.casefold()
        if key not in seen:
            seen.add(key)
            cleaned.append(item)
    return cleaned


def _extract_arxiv_bare_id(raw: str) -> str:
    text = raw.strip()
    if text.lower().startswith("arxiv:"):
        text = text[len("arxiv:") :].strip()

    if "://" in text or text.lower().startswith("arxiv.org/"):
        parsed = urlparse(text if "://" in text else f"https://{text}")
        path = parsed.path.strip("/")
        for prefix in ("abs/", "pdf/"):
            if path.startswith(prefix):
                path = path[len(prefix) :]
                break
        if path.endswith(".pdf"):
            path = path[:-4]
        text = path.strip()

    return _ARXIV_VERSION_SUFFIX.sub("", text)


def canonicalize_paper_id(paper_id: str, source: str = "arxiv") -> str:
    """Return a stable canonical identifier, stripping arXiv version suffixes."""
    cleaned = _clean_text(paper_id)
    if not cleaned:
        raise ValueError("Paper identifier must not be empty.")

    lowered = cleaned.lower()
    is_arxiv = (
        source.strip().lower() == "arxiv"
        or lowered.startswith("arxiv:")
        or "arxiv.org/" in lowered
        or bool(_ARXIV_NEW_ID.match(cleaned))
        or bool(_ARXIV_OLD_ID.match(cleaned))
    )
    if is_arxiv:
        bare = _extract_arxiv_bare_id(cleaned)
        if not bare:
            raise ValueError(f"Malformed arXiv identifier: {paper_id!r}")
        return f"arxiv:{bare}"
    return cleaned


def normalize_paper(raw: Paper | Mapping[str, Any]) -> Paper:
    """Coerce and sanitize a `Paper` or raw mapping, handling missing/malformed metadata."""
    data: dict[str, Any] = raw.model_dump() if isinstance(raw, Paper) else dict(raw)

    source = _clean_text(data.get("source")) or "arxiv"
    raw_id = _clean_text(data.get("id"))
    raw_url = _clean_text(data.get("url"))

    if not raw_id and raw_url:
        raw_id = raw_url
    if not raw_id:
        raise ValueError("Paper metadata must include a non-empty 'id' or 'url'.")

    canonical_id = canonicalize_paper_id(raw_id, source=source)
    title = _clean_text(data.get("title")) or f"Untitled Paper ({canonical_id})"
    abstract = _clean_text(data.get("abstract"))
    authors = _clean_str_list(data.get("authors"))
    categories = _clean_str_list(data.get("categories"))
    published = _clean_text(data.get("published")) or None
    doi = _clean_text(data.get("doi")) or None

    url = raw_url
    if not url:
        if canonical_id.startswith("arxiv:"):
            bare = canonical_id[len("arxiv:") :]
            url = f"https://arxiv.org/abs/{bare}"
        else:
            url = canonical_id

    pdf_url = _clean_text(data.get("pdf_url")) or None
    if pdf_url is None and "arxiv.org/abs/" in url:
        pdf_url = url.replace("/abs/", "/pdf/", 1)

    return Paper(
        id=canonical_id,
        source=source,
        title=title,
        authors=authors,
        abstract=abstract,
        published=published,
        url=url,
        pdf_url=pdf_url,
        categories=categories,
        doi=doi,
    )


class LibraryStore(Protocol):
    """Contract for saving, retrieving, listing, and deleting collected papers."""

    def save_paper(
        self,
        paper: Paper | Mapping[str, Any],
        analysis: PaperAnalysis | None = None,
        tags: list[str] | None = None,
    ) -> LibraryEntry:
        """Persist or update a paper in the local library."""
        ...

    def get_paper(self, paper_id: str) -> LibraryEntry | None:
        """Fetch a single paper by canonical or raw ID."""
        ...

    def list_papers(
        self,
        tag: str | None = None,
        limit: int | None = None,
    ) -> list[LibraryEntry]:
        """List stored papers, optionally filtered by tag and limited in count."""
        ...

    def delete_paper(self, paper_id: str) -> bool:
        """Delete a paper by canonical or raw ID; return True if removed."""
        ...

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
        """Update metadata and/or tags for an existing paper; return None if not found."""
        ...

    def list_tags(self) -> list[str]:
        """Return distinct tags used across stored papers."""
        ...

    def count_papers(self) -> int:
        """Return total number of stored unique papers."""
        ...
