"""Pydantic request and response models for the ScholarLoop API facade."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator

from scholarloop.monitor.watcher import WatchCheckResult
from scholarloop.schemas import (
    AgentRunResult,
    LibraryEntry,
    Paper,
    PaperAnalysis,
    WatchTopic,
)


def _strip_required(value: str, field_name: str) -> str:
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValueError(f"{field_name} must not be empty.")
    return cleaned


class ResearchRequest(BaseModel):
    """Request payload for running the autonomous ScholarLoop agent."""

    goal: str = Field(..., min_length=1, max_length=2000)

    @field_validator("goal")
    @classmethod
    def _validate_goal(cls, value: str) -> str:
        return _strip_required(value, "goal")


class PaperSearchResponse(BaseModel):
    """Response payload for arXiv paper discovery."""

    count: int = Field(..., ge=0)
    papers: list[Paper] = Field(default_factory=list)


class AnalyzePaperRequest(BaseModel):
    """Request payload for structured Gemini paper analysis."""

    research_goal: str = Field(..., min_length=1, max_length=2000)
    paper_id: str | None = Field(default=None, max_length=300)
    title: str | None = Field(default=None, max_length=1000)
    abstract: str | None = Field(default=None, max_length=20000)
    authors: list[str] = Field(default_factory=list)
    url: str | None = Field(default=None, max_length=1000)
    published: str | None = Field(default=None, max_length=100)
    categories: list[str] = Field(default_factory=list)
    save_to_library: bool = Field(default=True)

    @field_validator("research_goal")
    @classmethod
    def _validate_goal(cls, value: str) -> str:
        return _strip_required(value, "research_goal")


class AnalyzePaperResponse(BaseModel):
    """Response payload for structured paper analysis."""

    saved_to_library: bool
    analysis: PaperAnalysis


class SavePaperRequest(BaseModel):
    """Request payload for saving a paper into the local library."""

    id: str | None = Field(default=None, max_length=300)
    paper_id: str | None = Field(default=None, max_length=300)
    source: str = Field(default="arxiv", max_length=50)
    title: str = Field(default="", max_length=1000)
    authors: list[str] = Field(default_factory=list)
    abstract: str = Field(default="", max_length=20000)
    published: str | None = Field(default=None, max_length=100)
    url: str = Field(default="", max_length=1000)
    pdf_url: str | None = Field(default=None, max_length=1000)
    categories: list[str] = Field(default_factory=list)
    doi: str | None = Field(default=None, max_length=200)
    tags: list[str] | None = Field(default=None)

    @model_validator(mode="after")
    def _validate_identifier(self) -> SavePaperRequest:
        resolved_id = (self.id or self.paper_id or self.url or "").strip()
        if not resolved_id:
            raise ValueError("Provide at least one of 'id', 'paper_id', or 'url'.")
        return self


class UpdatePaperRequest(BaseModel):
    """Request payload for updating metadata or tags on a saved paper."""

    title: str | None = Field(default=None, max_length=1000)
    authors: list[str] | None = Field(default=None)
    abstract: str | None = Field(default=None, max_length=20000)
    published: str | None = Field(default=None, max_length=100)
    url: str | None = Field(default=None, max_length=1000)
    pdf_url: str | None = Field(default=None, max_length=1000)
    categories: list[str] | None = Field(default=None)
    doi: str | None = Field(default=None, max_length=200)
    tags: list[str] | None = Field(default=None)
    add_tags: list[str] | None = Field(default=None)
    remove_tags: list[str] | None = Field(default=None)


class LibraryListResponse(BaseModel):
    """Response payload for listing saved library entries."""

    count: int = Field(..., ge=0)
    entries: list[LibraryEntry] = Field(default_factory=list)


class DeletePaperResponse(BaseModel):
    """Response payload for removing a paper from the library."""

    paper_id: str
    removed: bool


class CreateWatchTopicRequest(BaseModel):
    """Request payload for registering a monitored research topic."""

    topic: str = Field(..., min_length=1, max_length=300)
    query: str | None = Field(default=None, max_length=500)
    topic_id: str | None = Field(default=None, max_length=200)

    @field_validator("topic")
    @classmethod
    def _validate_topic(cls, value: str) -> str:
        return _strip_required(value, "topic")


class WatchTopicListResponse(BaseModel):
    """Response payload for listing monitored research topics."""

    count: int = Field(..., ge=0)
    topics: list[WatchTopic] = Field(default_factory=list)


class CheckWatchTopicsRequest(BaseModel):
    """Request payload for checking monitored topics for new papers."""

    topic_id: str | None = Field(default=None, max_length=200)
    max_results: int = Field(default=5, ge=1, le=50)
    save_new_papers: bool = Field(default=False)


class WatchCheckResponse(BaseModel):
    """Response payload summarizing a monitoring check run."""

    topics_checked: int = Field(..., ge=0)
    total_new_papers: int = Field(..., ge=0)
    results: list[WatchCheckResult] = Field(default_factory=list)


__all__ = [
    "AgentRunResult",
    "AnalyzePaperRequest",
    "AnalyzePaperResponse",
    "CheckWatchTopicsRequest",
    "CreateWatchTopicRequest",
    "DeletePaperResponse",
    "LibraryEntry",
    "LibraryListResponse",
    "Paper",
    "PaperAnalysis",
    "PaperSearchResponse",
    "ResearchRequest",
    "SavePaperRequest",
    "UpdatePaperRequest",
    "WatchCheckResponse",
    "WatchCheckResult",
    "WatchTopic",
    "WatchTopicListResponse",
]
