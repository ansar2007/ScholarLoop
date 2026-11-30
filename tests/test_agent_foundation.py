"""Unit tests for the ScholarLoop agent tool registry and bounded loop."""

from __future__ import annotations

from typing import Any

import pytest

from scholarloop.agent import tools as agent_tools
from scholarloop.agent.llm import LLMResponse, ToolCall
from scholarloop.agent.loop import ScholarLoopAgent
from scholarloop.agent.tools import ToolRegistry
from scholarloop.config import Settings
from scholarloop.schemas import Paper


class FakeLLM:
    """Deterministic fake LLM backend for offline agent loop tests."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def generate(
        self,
        contents: list[Any],
        system_instruction: str,
        tool_declarations: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        self.calls.append(
            {
                "contents_len": len(contents),
                "system_instruction": system_instruction,
                "tool_declarations": tool_declarations,
            }
        )
        if not self._responses:
            return LLMResponse(text="No more scripted responses.")
        return self._responses.pop(0)


def test_tool_registry_handles_success_unknown_and_errors() -> None:
    registry = ToolRegistry()
    registry.register(
        name="echo",
        description="Echo text",
        parameters_json_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        handler=lambda text: {"echoed": text},
    )
    registry.register(
        name="boom",
        description="Always raises",
        parameters_json_schema={"type": "object", "properties": {}},
        handler=lambda: (_ for _ in ()).throw(RuntimeError("failed")),
    )

    ok_res = registry.execute("echo", {"text": "hello"})
    assert ok_res.ok is True
    assert ok_res.data == {"echoed": "hello"}

    missing_res = registry.execute("missing", {})
    assert missing_res.ok is False
    assert "Unknown tool" in (missing_res.error or "")

    err_res = registry.execute("boom", {})
    assert err_res.ok is False
    assert err_res.error == "failed"


def test_agent_executes_tool_and_synthesizes_answer() -> None:
    registry = ToolRegistry()
    registry.register(
        name="search_arxiv_papers",
        description="Mock arXiv search",
        parameters_json_schema={"type": "object", "properties": {"query": {"type": "string"}}},
        handler=lambda query: {
            "count": 1,
            "papers": [
                {
                    "id": "arxiv:2501.00001",
                    "source": "arxiv",
                    "title": "Modular Research Agents",
                    "authors": ["Ada Lovelace"],
                    "abstract": "Testing modular agent architectures.",
                    "url": "https://arxiv.org/abs/2501.00001",
                }
            ],
        },
    )

    fake_llm = FakeLLM(
        responses=[
            LLMResponse(tool_calls=[ToolCall(name="search_arxiv_papers", args={"query": "agents"})]),
            LLMResponse(text="Found 'Modular Research Agents' (arxiv:2501.00001)."),
        ]
    )
    agent = ScholarLoopAgent(settings=Settings(max_agent_steps=4), llm=fake_llm, registry=registry)
    result = agent.run("Find papers on modular research agents")

    assert result.steps_taken == 2
    assert "Modular Research Agents" in result.answer
    assert len(result.papers_found) == 1
    assert result.papers_found[0].id == "arxiv:2501.00001"
    assert [step.action for step in result.trace] == ["search_arxiv_papers", "final_answer"]


def test_agent_enforces_max_steps_bound() -> None:
    registry = ToolRegistry()
    registry.register(
        name="ping",
        description="Ping",
        parameters_json_schema={"type": "object", "properties": {}},
        handler=lambda: {"pong": True},
    )

    infinite_calls = [
        LLMResponse(tool_calls=[ToolCall(name="ping", args={})]),
        LLMResponse(tool_calls=[ToolCall(name="ping", args={})]),
        LLMResponse(tool_calls=[ToolCall(name="ping", args={})]),
    ]
    agent = ScholarLoopAgent(
        settings=Settings(max_agent_steps=2),
        llm=FakeLLM(infinite_calls),
        registry=registry,
    )
    result = agent.run("Loop test")

    assert result.steps_taken == 2
    assert "Reached max agent steps (2)" in result.answer


def test_agent_rejects_empty_goal() -> None:
    agent = ScholarLoopAgent(settings=Settings(), llm=FakeLLM([]), registry=ToolRegistry())
    with pytest.raises(ValueError):
        agent.run("   ")



def test_openalex_tool_is_registered_and_executable(monkeypatch) -> None:
    captured: dict[str, Any] = {}

    def fake_search_openalex(
        query: str,
        max_results: int,
        timeout: float,
    ) -> list[Paper]:
        captured["query"] = query
        captured["max_results"] = max_results
        captured["timeout"] = timeout

        return [
            Paper(
                id="openalex:W123456",
                source="openalex",
                title="Machine Learning Research",
                authors=["Ada Lovelace"],
                abstract="A test abstract.",
                published="2025-01-01",
                url="https://openalex.org/W123456",
            )
        ]

    monkeypatch.setattr(
        agent_tools,
        "search_openalex",
        fake_search_openalex,
    )

    settings = Settings(request_timeout=23.0)
    registry = agent_tools.build_default_registry(settings)

    declarations = registry.declarations()

    assert any(
        declaration["name"] == "search_openalex_papers"
        for declaration in declarations
    )

    result = registry.execute(
        "search_openalex_papers",
        {
            "query": "machine learning",
            "max_results": 3,
        },
    )

    assert result.ok is True
    assert result.data["count"] == 1
    assert result.data["papers"][0]["id"] == "openalex:W123456"
    assert result.data["papers"][0]["title"] == "Machine Learning Research"

    assert captured == {
        "query": "machine learning",
        "max_results": 3,
        "timeout": 23.0,
    }


def test_arxiv_tool_is_registered_and_executable(monkeypatch) -> None:
    captured: dict[str, Any] = {}

    def fake_search_arxiv(
        query: str,
        max_results: int,
        timeout: float,
    ) -> list[Paper]:
        captured["query"] = query
        captured["max_results"] = max_results
        captured["timeout"] = timeout

        return [
            Paper(
                id="arxiv:2501.01234v1",
                source="arxiv",
                title="Autonomous Research Agents",
                authors=["Grace Hopper"],
                abstract="A test arXiv abstract.",
                published="2025-01-03T12:00:00Z",
                url="https://arxiv.org/abs/2501.01234v1",
            )
        ]

    monkeypatch.setattr(
        agent_tools,
        "search_arxiv",
        fake_search_arxiv,
    )

    settings = Settings(request_timeout=19.0)
    registry = agent_tools.build_default_registry(settings)

    declarations = registry.declarations()

    assert any(
        declaration["name"] == "search_arxiv_papers"
        for declaration in declarations
    )

    result = registry.execute(
        "search_arxiv_papers",
        {
            "query": "autonomous agents",
            "max_results": 4,
        },
    )

    assert result.ok is True
    assert result.data["count"] == 1
    assert result.data["papers"][0]["id"] == "arxiv:2501.01234v1"
    assert result.data["papers"][0]["title"] == "Autonomous Research Agents"

    assert captured == {
        "query": "autonomous agents",
        "max_results": 4,
        "timeout": 19.0,
    }


def test_discovery_tools_expose_max_results_bounds() -> None:
    registry = agent_tools.build_default_registry(Settings())
    declarations = {decl["name"]: decl for decl in registry.declarations()}

    for tool_name in ("search_arxiv_papers", "search_openalex_papers"):
        max_results_schema = declarations[tool_name]["parameters_json_schema"]["properties"]["max_results"]
        assert max_results_schema["minimum"] == 1
        assert max_results_schema["maximum"] == 20


def test_arxiv_tool_returns_error_on_exception(monkeypatch) -> None:
    def failing_search_arxiv(*args: Any, **kwargs: Any) -> list[Paper]:
        raise RuntimeError("arXiv service unavailable")

    monkeypatch.setattr(agent_tools, "search_arxiv", failing_search_arxiv)

    registry = agent_tools.build_default_registry(Settings())
    result = registry.execute("search_arxiv_papers", {"query": "agents"})

    assert result.ok is False
    assert result.tool_name == "search_arxiv_papers"
    assert "arXiv service unavailable" in (result.error or "")


def test_openalex_tool_returns_error_on_exception(monkeypatch) -> None:
    def failing_search_openalex(*args: Any, **kwargs: Any) -> list[Paper]:
        raise ValueError("Invalid JSON response from OpenAlex API.")

    monkeypatch.setattr(agent_tools, "search_openalex", failing_search_openalex)

    registry = agent_tools.build_default_registry(Settings())
    result = registry.execute("search_openalex_papers", {"query": "agents"})

    assert result.ok is False
    assert result.tool_name == "search_openalex_papers"
    assert "Invalid JSON response from OpenAlex API." in (result.error or "")
