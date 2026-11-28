"""Unit tests for GeminiPaperAnalyzer, analyze_paper tool, and Storage integration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scholarloop.agent.llm import LLMResponse, ToolCall
from scholarloop.agent.loop import ScholarLoopAgent
from scholarloop.agent.tools import build_default_registry
from scholarloop.analysis import GeminiPaperAnalyzer, PaperAnalysisError, PaperAnalyzer
from scholarloop.config import Settings
from scholarloop.schemas import Paper
from scholarloop.storage import SQLiteLibraryStore


class ScriptedLLM:
    """Offline mock LLM returning scripted responses or raising scripted errors."""

    def __init__(self, outcomes: list[LLMResponse | Exception]) -> None:
        self._outcomes = list(outcomes)
        self.prompts: list[str] = []
        self.system_instructions: list[str] = []

    def generate(
        self,
        contents: list[Any],
        system_instruction: str,
        tool_declarations: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        self.system_instructions.append(system_instruction)
        if contents:
            self.prompts.append(str(contents[-1]))
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _sample_paper(
    paper_id: str = "arxiv:2501.01234v1",
    title: str = "Modular Autonomous Research Agents",
    abstract: str = "We evaluate a modular multi-step agent architecture for literature triage.",
) -> Paper:
    return Paper(
        id=paper_id,
        source="arxiv",
        title=title,
        authors=["Ada Lovelace", "Alan Turing"],
        abstract=abstract,
        published="2025-01-10T00:00:00Z",
        url="https://arxiv.org/abs/2501.01234v1",
        categories=["cs.AI", "cs.IR"],
    )


def _valid_analysis_json(**overrides: Any) -> str:
    payload: dict[str, Any] = {
        "summary": "Introduces a modular research agent that separates discovery, analysis, and storage.",
        "research_objectives": [
            "Decouple academic retrieval from synthesis.",
            "Improve reproducibility of literature triage.",
        ],
        "methodology": "Comparative evaluation on 50 arXiv benchmark queries using tool-calling loops.",
        "key_findings": [
            "Modular tool boundaries cut integration defects by 40%.",
            "Structured JSON schemas stabilize downstream persistence.",
        ],
        "limitations": "Evaluated only on computer science arXiv preprints.",
        "research_implications": "Provides a reusable blueprint for domain-specific research assistants.",
        "relevance_score": 0.91,
        "relevance_justification": "Directly addresses modular research agent design.",
        "tags": ["agents", "literature-review", "Agents"],
    }
    payload.update(overrides)
    return json.dumps(payload)


def test_analyzer_produces_full_structured_analysis() -> None:
    llm = ScriptedLLM([LLMResponse(text=_valid_analysis_json())])
    analyzer = PaperAnalyzer(settings=Settings(), llm=llm)

    result = analyzer.analyze(
        _sample_paper(),
        research_goal="Design a modular autonomous academic research agent",
    )

    assert result.paper_id == "arxiv:2501.01234"
    assert "modular research agent" in result.summary
    assert len(result.research_objectives) == 2
    assert result.methodology is not None
    assert len(result.key_findings) == 2
    assert result.limitations == "Evaluated only on computer science arXiv preprints."
    assert result.research_implications is not None
    assert result.relevance_score == 0.91
    assert result.relevance_justification == "Directly addresses modular research agent design."
    assert result.tags == ["agents", "literature-review"]


def test_analyzer_parses_fenced_json_overview_fallback_and_clamps_score() -> None:
    fenced = (
        "```json\n"
        + json.dumps(
            {
                "overview": "Overview fallback works.",
                "research_objectives": "Single objective string",
                "key_findings": ["Finding A"],
                "relevance_score": 1.35,
                "relevance_justification": "Highly aligned.",
            }
        )
        + "\n```"
    )
    analyzer = GeminiPaperAnalyzer(settings=Settings(), llm=ScriptedLLM([LLMResponse(text=fenced)]))
    result = analyzer.analyze(_sample_paper(), research_goal="Test fenced JSON")

    assert result.summary == "Overview fallback works."
    assert result.research_objectives == ["Single objective string"]
    assert result.relevance_score == 1.0


def test_analyzer_handles_missing_abstract_gracefully() -> None:
    llm = ScriptedLLM([LLMResponse(text=_valid_analysis_json(limitations=None, relevance_score=0.45))])
    analyzer = GeminiPaperAnalyzer(settings=Settings(), llm=llm)

    paper = _sample_paper(abstract="")
    result = analyzer.analyze(paper, research_goal="Assess title-only paper")

    assert result.limitations is not None
    assert "abstract" in result.limitations.lower()
    assert result.relevance_score == 0.45


def test_analyzer_validates_inputs_and_missing_content() -> None:
    analyzer = GeminiPaperAnalyzer(settings=Settings(), llm=ScriptedLLM([]))

    with pytest.raises(ValueError):
        analyzer.analyze(_sample_paper(), research_goal="   ")

    with pytest.raises(ValueError):
        analyzer.analyze({"id": "arxiv:2501.01234", "title": "", "abstract": ""}, research_goal="goal")

    with pytest.raises(ValueError):
        analyzer.analyze({"title": "No ID"}, research_goal="goal")


@pytest.mark.parametrize(
    "outcome",
    [
        RuntimeError("429 quota exceeded"),
        LLMResponse(text=""),
        LLMResponse(text="Not valid JSON at all"),
        LLMResponse(text='{"summary": "", "relevance_score": 0.5}'),
        LLMResponse(text='{"summary": "Ok", "relevance_score": "high"}'),
    ],
)
def test_analyzer_handles_api_errors_and_malformed_responses(outcome: LLMResponse | Exception) -> None:
    analyzer = GeminiPaperAnalyzer(settings=Settings(), llm=ScriptedLLM([outcome]))
    with pytest.raises(PaperAnalysisError):
        analyzer.analyze(_sample_paper(), research_goal="Check failure resilience")


@pytest.mark.parametrize(
    "raw_payload",
    [
        '{"summary": "Ok", "relevance_score": NaN}',
        '{"summary": "Ok", "relevance_score": Infinity}',
        '{"summary": "Ok", "relevance_score": -Infinity}',
        '{"summary": "Ok", "relevance_score": "NaN"}',
        '{"summary": "Ok", "relevance_score": "inf"}',
        '{"summary": "Ok", "relevance_score": "-inf"}',
    ],
)
def test_analyzer_rejects_non_finite_relevance_scores(raw_payload: str) -> None:
    analyzer = GeminiPaperAnalyzer(settings=Settings(), llm=ScriptedLLM([LLMResponse(text=raw_payload)]))
    with pytest.raises(PaperAnalysisError):
        analyzer.analyze(_sample_paper(), research_goal="Reject non-finite score")


@pytest.mark.parametrize(
    ("raw_score", "expected_score"),
    [
        (-0.25, 0.0),
        (0.0, 0.0),
        (0.75, 0.75),
        (1.35, 1.0),
    ],
)
def test_analyzer_clamps_finite_relevance_scores(raw_score: float, expected_score: float) -> None:
    analyzer = GeminiPaperAnalyzer(
        settings=Settings(),
        llm=ScriptedLLM([LLMResponse(text=_valid_analysis_json(relevance_score=raw_score))]),
    )
    result = analyzer.analyze(_sample_paper(), research_goal="Clamp finite score")
    assert result.relevance_score == expected_score


def test_analysis_persists_cleanly_in_sqlite_storage(tmp_path: Path) -> None:
    store = SQLiteLibraryStore(tmp_path / "library.db")
    analyzer = GeminiPaperAnalyzer(
        settings=Settings(),
        llm=ScriptedLLM([LLMResponse(text=_valid_analysis_json())]),
    )
    paper = _sample_paper()
    analysis = analyzer.analyze(paper, research_goal="Modular agent survey")

    store.save_paper(paper, analysis=analysis, tags=analysis.tags)
    retrieved = store.get_paper("arxiv:2501.01234v1")

    assert retrieved is not None
    assert retrieved.analysis is not None
    assert retrieved.analysis.research_objectives == analysis.research_objectives
    assert retrieved.analysis.research_implications == analysis.research_implications
    assert retrieved.analysis.relevance_justification == analysis.relevance_justification
    assert retrieved.analysis.relevance_score == 0.91


def test_analyze_paper_tool_and_agent_integration(tmp_path: Path) -> None:
    store = SQLiteLibraryStore(tmp_path / "agent_library.db")
    analyzer_llm = ScriptedLLM(
        [
            LLMResponse(text=_valid_analysis_json()),
            LLMResponse(text=_valid_analysis_json(relevance_score=0.77)),
        ]
    )
    analyzer = GeminiPaperAnalyzer(settings=Settings(), llm=analyzer_llm)
    registry = build_default_registry(settings=Settings(), analyzer=analyzer, store=store)

    # 1. Agent invokes analyze_paper tool with inline paper metadata and saves to storage.
    agent_llm = ScriptedLLM(
        [
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="analyze_paper",
                        args={
                            "research_goal": "Modular agent architectures",
                            "paper_id": "arxiv:2501.01234v1",
                            "title": "Modular Autonomous Research Agents",
                            "abstract": "Evaluates modular research tools.",
                            "url": "https://arxiv.org/abs/2501.01234v1",
                        },
                    )
                ]
            ),
            LLMResponse(text="Analyzed arxiv:2501.01234 (relevance 0.91) and saved it to your library."),
        ]
    )
    agent = ScholarLoopAgent(
        settings=Settings(max_agent_steps=4),
        llm=agent_llm,
        registry=registry,
    )
    run_result = agent.run("Analyze arxiv:2501.01234 for modular agent architectures")

    assert run_result.steps_taken == 2
    assert "0.91" in run_result.answer
    assert store.count_papers() == 1

    # 2. analyze_paper can also look up an already-saved paper solely by paper_id.
    lookup_res = registry.execute(
        "analyze_paper",
        {
            "research_goal": "Follow-up evaluation",
            "paper_id": "arxiv:2501.01234",
            "save_to_library": True,
        },
    )
    assert lookup_res.ok is True
    assert lookup_res.data["saved_to_library"] is True
    assert lookup_res.data["analysis"]["relevance_score"] == 0.77

    # 3. Missing paper_id not in storage returns a clean ToolResult error.
    missing_res = registry.execute(
        "analyze_paper",
        {"research_goal": "Missing", "paper_id": "arxiv:9999.99999"},
    )
    assert missing_res.ok is False
    assert "not found" in (missing_res.error or "")
