"""Unit tests for shared ScholarLoop data schemas."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from scholarloop.schemas import AgentRunResult, AgentStep, Paper, PaperAnalysis


def test_paper_and_analysis_contracts() -> None:
    paper = Paper(
        id="arxiv:2401.00001",
        title="Agentic Research Loops",
        authors=["Ada Lovelace", "Alan Turing"],
        abstract="A study on autonomous literature workflows.",
        url="https://arxiv.org/abs/2401.00001",
    )
    analysis = PaperAnalysis(
        paper_id=paper.id,
        summary="Proposes an autonomous loop for discovery and synthesis.",
        key_findings=["Improves recall over single-shot search."],
        relevance_score=0.92,
        tags=["agents", "ir"],
    )
    run = AgentRunResult(
        goal="Find papers on agentic literature review",
        answer="Found 1 relevant paper.",
        steps_taken=2,
        papers_found=[paper],
        trace=[AgentStep(step=1, action="search_arxiv_papers", detail="query='agentic'")],
    )
    assert analysis.relevance_score == 0.92
    assert run.papers_found[0].id == "arxiv:2401.00001"


def test_relevance_score_bounds() -> None:
    with pytest.raises(ValidationError):
        PaperAnalysis(
            paper_id="arxiv:1",
            summary="Invalid score",
            relevance_score=1.5,
        )
