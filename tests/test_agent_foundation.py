"""Unit tests for the ScholarLoop agent tool registry and bounded loop."""

from __future__ import annotations

from typing import Any

import pytest

from scholarloop.agent.llm import LLMResponse, ToolCall
from scholarloop.agent.loop import ScholarLoopAgent
from scholarloop.agent.tools import ToolRegistry
from scholarloop.config import Settings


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
