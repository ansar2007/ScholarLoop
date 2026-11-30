"""Paper discovery and analysis routes (`/papers/search`, `/papers/analyze`)."""

from __future__ import annotations

import logging
from typing import Any
import xml.etree.ElementTree as ET

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status

from scholarloop.analysis.analyzer import PaperAnalysisError, PaperAnalyzerProtocol
from scholarloop.api.dependencies import (
    extract_safe_error_info,
    get_analyzer,
    get_library_store,
    get_settings,
    is_missing_gemini_credentials,
    is_structured_output_error,
)
from scholarloop.api.models import (
    AnalyzePaperRequest,
    AnalyzePaperResponse,
    PaperSearchResponse,
)
from scholarloop.config import Settings
from scholarloop.discovery.arxiv import search_arxiv
from scholarloop.storage.store import LibraryStore

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/papers", tags=["papers"])


@router.get("/search", response_model=PaperSearchResponse)
def search_papers(
    query: str = Query(..., min_length=1, max_length=500, description="Topic or arXiv query"),
    max_results: int = Query(default=5, ge=1, le=50, description="Maximum results (1-50)"),
    settings: Settings = Depends(get_settings),
) -> PaperSearchResponse:
    """Search arXiv for papers matching `query`."""
    cleaned_query = " ".join(query.split())
    if not cleaned_query:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Search query must not be empty.",
        )

    try:
        papers = search_arxiv(
            query=cleaned_query,
            max_results=max_results,
            timeout=settings.request_timeout,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except (httpx.HTTPError, ET.ParseError) as exc:
        exc_class, upstream_status = extract_safe_error_info(exc)
        logger.warning(
            "Paper discovery failed: category=%s exc_class=%s upstream_status=%s",
            "upstream_discovery_error",
            exc_class,
            upstream_status,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Upstream arXiv discovery request failed.",
        ) from exc

    return PaperSearchResponse(count=len(papers), papers=papers)


@router.post("/analyze", response_model=AnalyzePaperResponse)
def analyze_paper(
    payload: AnalyzePaperRequest,
    analyzer: PaperAnalyzerProtocol = Depends(get_analyzer),
    library_store: LibraryStore = Depends(get_library_store),
) -> AnalyzePaperResponse:
    """Run structured Gemini analysis on a paper (inline metadata or saved paper_id)."""
    has_inline = bool((payload.title or "").strip() or (payload.abstract or "").strip())

    if payload.paper_id and not has_inline:
        stored = library_store.get_paper(payload.paper_id)
        if stored is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Paper '{payload.paper_id}' was not found in the library.",
            )
        paper_input: Any = stored.paper
    else:
        paper_input = {
            "id": payload.paper_id or payload.url or "",
            "title": payload.title or "",
            "abstract": payload.abstract or "",
            "authors": payload.authors,
            "url": payload.url or "",
            "published": payload.published,
            "categories": payload.categories,
        }

    try:
        analysis = analyzer.analyze(paper_input, research_goal=payload.research_goal)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except PaperAnalysisError as exc:
        exc_class, upstream_status = extract_safe_error_info(exc)
        if is_missing_gemini_credentials(exc):
            logger.warning(
                "Paper analysis unavailable: category=%s exc_class=%s upstream_status=%s",
                "missing_credentials",
                exc_class,
                upstream_status,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Gemini API credentials are not configured on the server.",
            ) from exc
        if is_structured_output_error(exc):
            logger.warning(
                "Paper analysis failed: category=%s exc_class=%s upstream_status=%s",
                "invalid_structured_output",
                exc_class,
                upstream_status,
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Paper analysis failed due to malformed or incomplete model output.",
            ) from exc
        logger.warning(
            "Paper analysis failed: category=%s exc_class=%s upstream_status=%s",
            "upstream_gemini_api_error",
            exc_class,
            upstream_status,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Paper analysis failed due to an upstream LLM error.",
        ) from exc
    except Exception as exc:  # noqa: BLE001
        exc_class, upstream_status = extract_safe_error_info(exc)
        if is_missing_gemini_credentials(exc):
            logger.warning(
                "Paper analysis unavailable: category=%s exc_class=%s upstream_status=%s",
                "missing_credentials",
                exc_class,
                upstream_status,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Gemini API credentials are not configured on the server.",
            ) from exc
        logger.warning(
            "Paper analysis failed: category=%s exc_class=%s upstream_status=%s",
            "unexpected_error",
            exc_class,
            upstream_status,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Paper analysis failed unexpectedly.",
        ) from exc

    saved = False
    if payload.save_to_library:
        library_store.save_paper(paper_input, analysis=analysis, tags=analysis.tags)
        saved = True

    return AnalyzePaperResponse(saved_to_library=saved, analysis=analysis)
