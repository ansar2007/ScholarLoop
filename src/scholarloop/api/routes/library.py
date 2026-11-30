"""Library CRUD routes (`/library`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from scholarloop.api.dependencies import get_library_store
from scholarloop.api.models import (
    DeletePaperResponse,
    LibraryEntry,
    LibraryListResponse,
    SavePaperRequest,
    UpdatePaperRequest,
)
from scholarloop.storage.store import LibraryStore

router = APIRouter(prefix="/library", tags=["library"])


@router.get("", response_model=LibraryListResponse)
@router.get("/", response_model=LibraryListResponse, include_in_schema=False)
def list_library_papers(
    tag: str | None = Query(default=None, max_length=100, description="Optional tag filter"),
    limit: int = Query(default=20, ge=1, le=100, description="Maximum entries (1-100)"),
    store: LibraryStore = Depends(get_library_store),
) -> LibraryListResponse:
    """List saved papers from the local library."""
    entries = store.list_papers(tag=tag, limit=limit)
    return LibraryListResponse(count=len(entries), entries=entries)


@router.post("", response_model=LibraryEntry, status_code=status.HTTP_201_CREATED)
def save_library_paper(
    payload: SavePaperRequest,
    store: LibraryStore = Depends(get_library_store),
) -> LibraryEntry:
    """Save or update a paper in the local library."""
    resolved_id = (payload.id or payload.paper_id or payload.url or "").strip()
    try:
        return store.save_paper(
            {
                "id": resolved_id,
                "source": payload.source,
                "title": payload.title,
                "authors": payload.authors,
                "abstract": payload.abstract,
                "published": payload.published,
                "url": payload.url,
                "pdf_url": payload.pdf_url,
                "categories": payload.categories,
                "doi": payload.doi,
            },
            tags=payload.tags,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.get("/{paper_id:path}", response_model=LibraryEntry)
def get_library_paper(
    paper_id: str,
    store: LibraryStore = Depends(get_library_store),
) -> LibraryEntry:
    """Retrieve a single saved paper (supports IDs containing slashes)."""
    try:
        entry = store.get_paper(paper_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper '{paper_id}' was not found in the library.",
        )
    return entry


@router.put("/{paper_id:path}", response_model=LibraryEntry)
def update_library_paper(
    paper_id: str,
    payload: UpdatePaperRequest,
    store: LibraryStore = Depends(get_library_store),
) -> LibraryEntry:
    """Update metadata and/or tags for an existing saved paper."""
    try:
        entry = store.update_paper(
            paper_id,
            title=payload.title,
            authors=payload.authors,
            abstract=payload.abstract,
            published=payload.published,
            url=payload.url,
            pdf_url=payload.pdf_url,
            categories=payload.categories,
            doi=payload.doi,
            tags=payload.tags,
            add_tags=payload.add_tags,
            remove_tags=payload.remove_tags,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper '{paper_id}' was not found in the library.",
        )
    return entry


@router.delete("/{paper_id:path}", response_model=DeletePaperResponse)
def delete_library_paper(
    paper_id: str,
    store: LibraryStore = Depends(get_library_store),
) -> DeletePaperResponse:
    """Remove a saved paper from the library."""
    try:
        removed = store.delete_paper(paper_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if not removed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper '{paper_id}' was not found in the library.",
        )
    return DeletePaperResponse(paper_id=paper_id, removed=True)
