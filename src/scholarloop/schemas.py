"""Shared data contracts across all ScholarLoop modules."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Paper(BaseModel):
    """Normalized academic paper metadata returned by discovery sources."""

    id: str = Field(..., min_length=1, description="Canonical identifier, e.g. 'arxiv:2401.00001'")
    source: str = Field(default="arxiv")
    title: str = Field(..., min_length=1)
    authors: list[str] = Field(default_factory=list)
    abstract: str = Field(default="")
    published: str | None = Field(default=None)
    url: str = Field(..., min_length=1)
    pdf_url: str | None = Field(default=None)
    categories: list[str] = Field(default_factory=list)
    doi: str | None = Field(default=None)


class PaperAnalysis(BaseModel):
    """Structured analysis produced for a single paper."""

    paper_id: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    research_objectives: list[str] = Field(default_factory=list)
    methodology: str | None = Field(default=None)
    key_findings: list[str] = Field(default_factory=list)
    limitations: str | None = Field(default=None)
    research_implications: str | None = Field(default=None)
    relevance_score: float = Field(default=0.0, ge=0.0, le=1.0)
    relevance_justification: str | None = Field(default=None)
    tags: list[str] = Field(default_factory=list)


class LibraryEntry(BaseModel):
    """Persisted library record combining paper metadata and optional analysis."""

    paper: Paper
    analysis: PaperAnalysis | None = Field(default=None)
    tags: list[str] = Field(default_factory=list)
    saved_at: str = Field(..., min_length=1)


class WatchTopic(BaseModel):
    """Monitored research topic tracked for newly published papers."""

    id: str = Field(..., min_length=1)
    topic: str = Field(..., min_length=1)
    query: str = Field(..., min_length=1)
    last_checked: str | None = Field(default=None)
    seen_paper_ids: list[str] = Field(default_factory=list)


class ToolResult(BaseModel):
    """Standardized response envelope for agent tool execution."""

    tool_name: str = Field(..., min_length=1)
    ok: bool = Field(default=True)
    data: Any = Field(default=None)
    error: str | None = Field(default=None)


class AgentStep(BaseModel):
    """Trace entry for a single step in the agent loop."""

    step: int = Field(..., ge=1)
    action: str = Field(..., min_length=1)
    detail: str = Field(default="")


class AgentRunResult(BaseModel):
    """Final structured output of a ScholarLoop agent execution."""

    goal: str = Field(..., min_length=1)
    answer: str = Field(default="")
    steps_taken: int = Field(default=0, ge=0)
    papers_found: list[Paper] = Field(default_factory=list)
    trace: list[AgentStep] = Field(default_factory=list)
