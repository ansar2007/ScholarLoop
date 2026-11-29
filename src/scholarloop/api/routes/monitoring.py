"""Research monitoring routes (`/monitor/topics`, `/monitor/check`)."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Body, Depends, HTTPException, status

from scholarloop.api.dependencies import get_library_store, get_monitor
from scholarloop.api.models import (
    CheckWatchTopicsRequest,
    CreateWatchTopicRequest,
    WatchCheckResponse,
    WatchTopic,
    WatchTopicListResponse,
)
from scholarloop.monitor.watcher import ResearchMonitor
from scholarloop.storage.store import LibraryStore

router = APIRouter(prefix="/monitor", tags=["monitoring"])


@router.get("/topics", response_model=WatchTopicListResponse)
def list_watch_topics(
    monitor: ResearchMonitor = Depends(get_monitor),
) -> WatchTopicListResponse:
    """List all monitored research topics."""
    topics = monitor.list_topics()
    return WatchTopicListResponse(count=len(topics), topics=topics)


@router.post("/topics", response_model=WatchTopic, status_code=status.HTTP_201_CREATED)
def create_watch_topic(
    payload: CreateWatchTopicRequest,
    monitor: ResearchMonitor = Depends(get_monitor),
) -> WatchTopic:
    """Register or update a monitored research topic."""
    try:
        return monitor.add_topic(
            topic=payload.topic,
            query=payload.query,
            topic_id=payload.topic_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.post("/check", response_model=WatchCheckResponse)
def check_watch_topics(
    payload: CheckWatchTopicsRequest = Body(default_factory=CheckWatchTopicsRequest),
    monitor: ResearchMonitor = Depends(get_monitor),
    library_store: LibraryStore = Depends(get_library_store),
) -> WatchCheckResponse:
    """Check one or all monitored topics for unseen papers."""
    try:
        results = (
            [monitor.check_topic(payload.topic_id, max_results=payload.max_results)]
            if payload.topic_id
            else monitor.check_all_topics(max_results=payload.max_results)
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Upstream paper discovery failed while checking topic.",
        ) from exc

    if payload.save_new_papers:
        for res in results:
            for paper in res.new_papers:
                library_store.save_paper(paper, tags=[res.topic.topic])

    return WatchCheckResponse(
        topics_checked=len(results),
        total_new_papers=sum(len(res.new_papers) for res in results),
        results=results,
    )
