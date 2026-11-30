"""Cross-module integration tests verifying Library interaction with Discovery, Analysis, and Monitoring."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from scholarloop.agent.llm import LLMResponse, ToolCall
from scholarloop.agent.loop import ScholarLoopAgent
from scholarloop.agent.tools import build_default_registry
from scholarloop.analysis import GeminiPaperAnalyzer
from scholarloop.config import Settings
from scholarloop.discovery.arxiv import search_arxiv
from scholarloop.monitor import ResearchMonitor, SQLiteWatchStore
from scholarloop.storage import SQLiteLibraryStore


class FakeLLM:
    """Deterministic offline LLM backend."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)

    def generate(
        self,
        contents: list[Any],
        system_instruction: str,
        tool_declarations: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        return self._responses.pop(0) if self._responses else LLMResponse(text="Done.")


def _atom_feed(entries: list[tuple[str, str]]) -> str:
    items = "\n".join(
        f"""
        <entry>
          <id>http://arxiv.org/abs/{arxiv_id}</id>
          <published>2025-03-01T00:00:00Z</published>
          <title>{title}</title>
          <summary>Study of {title} in autonomous research pipelines.</summary>
          <author><name>Ada Lovelace</name></author>
          <link rel="alternate" type="text/html" href="https://arxiv.org/abs/{arxiv_id}"/>
          <category term="cs.AI"/>
        </entry>
        """
        for arxiv_id, title in entries
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom">'
        f"{items}"
        "</feed>"
    )


def test_library_tools_update_tag_and_remove_workflow(tmp_path: Path) -> None:
    db_file = tmp_path / "library_tools.db"
    store = SQLiteLibraryStore(db_file)
    monitor = ResearchMonitor(watch_store=SQLiteWatchStore(db_file), search_fn=lambda q, n: [])
    registry = build_default_registry(
        settings=Settings(db_path=db_file),
        analyzer=GeminiPaperAnalyzer(
            settings=Settings(),
            llm=FakeLLM(
                [
                    LLMResponse(
                        text=json.dumps(
                            {
                                "summary": "Covers structured memory for research agents.",
                                "research_objectives": ["Evaluate SQLite persistence."],
                                "methodology": "Empirical ablation.",
                                "key_findings": ["Deduplication prevents stale alerts."],
                                "limitations": "Single-user local store.",
                                "research_implications": "Enables offline reproducibility.",
                                "relevance_score": 0.9,
                                "relevance_justification": "Matches library goals.",
                                "tags": ["agents", "memory"],
                            }
                        )
                    )
                ]
            ),
        ),
        store=store,
        monitor=monitor,
    )

    # 1. Analyze & save paper to library
    analyzed = registry.execute(
        "analyze_paper",
        {
            "research_goal": "Organize research papers cleanly",
            "paper_id": "arxiv:2503.00001v1",
            "title": "Structured Memory for Research Agents",
            "abstract": "Evaluates SQLite deduplication and tagging.",
            "url": "https://arxiv.org/abs/2503.00001v1",
        },
    )
    assert analyzed.ok is True
    assert analyzed.data["saved_to_library"] is True

    # 2. Update metadata and tags while preserving analysis
    updated = registry.execute(
        "update_library_paper",
        {
            "paper_id": "2503.00001v2",
            "doi": "10.1000/mem.1",
            "add_tags": ["sqlite"],
            "remove_tags": ["memory"],
        },
    )
    assert updated.ok is True
    assert updated.data["entry"]["paper"]["doi"] == "10.1000/mem.1"
    assert updated.data["entry"]["tags"] == ["agents", "sqlite"]
    assert updated.data["entry"]["analysis"]["relevance_score"] == 0.9

    # 3. List library tags
    tags_res = registry.execute("list_library_tags", {})
    assert tags_res.ok is True
    assert tags_res.data["tags"] == ["agents", "sqlite"]

    # 4. Sync monitoring topics from library tags
    sync_res = registry.execute("sync_watch_topics_from_library", {"limit": 5})
    assert sync_res.ok is True
    assert {t["topic"] for t in sync_res.data["topics"]} == {"agents", "sqlite"}

    # 5. Remove paper via agent tool
    remove_res = registry.execute("remove_library_paper", {"paper_id": "arxiv:2503.00001"})
    assert remove_res.ok is True
    assert remove_res.data["removed"] is True
    assert store.count_papers() == 0

    # Updating a nonexistent paper fails cleanly via ToolResult
    missing_update = registry.execute(
        "update_library_paper",
        {"paper_id": "arxiv:2503.00001", "title": "Nope"},
    )
    assert missing_update.ok is False
    assert "not found" in (missing_update.error or "")


def test_end_to_end_discovery_analysis_library_monitoring_flow(tmp_path: Path) -> None:
    db_file = tmp_path / "e2e.db"
    store = SQLiteLibraryStore(db_file)

    feeds = [
        _atom_feed([("2503.10001v1", "ScholarLoop Foundations")]),
        _atom_feed([("2503.10001v2", "ScholarLoop Foundations"), ("2503.10002v1", "ScholarLoop Follow-Up")]),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=feeds.pop(0))

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        # Discovery -> Library
        discovered = search_arxiv("ScholarLoop", max_results=5, client=http_client)
        assert len(discovered) == 1

        # Analysis -> Library
        analyzer = GeminiPaperAnalyzer(
            settings=Settings(),
            llm=FakeLLM(
                [
                    LLMResponse(
                        text=json.dumps(
                            {
                                "summary": "Core ScholarLoop architecture.",
                                "key_findings": ["Clean module boundaries."],
                                "relevance_score": 0.94,
                                "tags": ["scholarloop"],
                            }
                        )
                    )
                ]
            ),
        )
        analysis = analyzer.analyze(discovered[0], research_goal="Build ScholarLoop")
        store.save_paper(discovered[0], analysis=analysis, tags=analysis.tags)

        # Monitoring synced from Library -> discovers only new paper on next arXiv poll
        monitor = ResearchMonitor(
            watch_store=SQLiteWatchStore(db_file),
            search_fn=lambda q, n: search_arxiv(q, max_results=n, client=http_client),
        )
        registry = build_default_registry(
            settings=Settings(db_path=db_file, max_agent_steps=5),
            analyzer=analyzer,
            store=store,
            monitor=monitor,
        )

        agent = ScholarLoopAgent(
            settings=Settings(db_path=db_file, max_agent_steps=5),
            llm=FakeLLM(
                [
                    LLMResponse(tool_calls=[ToolCall(name="sync_watch_topics_from_library", args={"limit": 3})]),
                    LLMResponse(
                        tool_calls=[
                            ToolCall(
                                name="check_watch_topics",
                                args={"save_new_papers": True, "max_results": 5},
                            )
                        ]
                    ),
                    LLMResponse(text="Synced topic 'scholarloop' and saved 2 papers into the library."),
                ]
            ),
            registry=registry,
        )
        result = agent.run("Sync my library interests to monitoring and save any newly discovered papers")

    assert result.steps_taken == 3
    assert store.count_papers() == 2
    assert store.get_paper("arxiv:2503.10001") is not None
    assert store.get_paper("arxiv:2503.10001").analysis is not None
    assert store.get_paper("arxiv:2503.10002") is not None
