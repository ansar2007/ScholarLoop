"""Unit and integration tests for the ScholarLoop Monitoring module and agent tools."""

from __future__ import annotations

import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

from scholarloop.agent.llm import LLMResponse, ToolCall
from scholarloop.agent.loop import ScholarLoopAgent
from scholarloop.agent.tools import build_default_registry
from scholarloop.config import Settings
from scholarloop.discovery.arxiv import search_arxiv
from scholarloop.monitor import ResearchMonitor, SQLiteWatchStore, make_topic_id
from scholarloop.schemas import Paper
from scholarloop.storage import SQLiteLibraryStore


def _atom_feed(entries: list[tuple[str, str]]) -> str:
    items = "\n".join(
        f"""
        <entry>
          <id>http://arxiv.org/abs/{arxiv_id}</id>
          <published>2025-02-01T00:00:00Z</published>
          <title>{title}</title>
          <summary>Abstract for {title}.</summary>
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


class ScriptedAgentLLM:
    """Offline fake LLM for testing agent loop tool orchestration."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)

    def generate(
        self,
        contents: list[Any],
        system_instruction: str,
        tool_declarations: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        return self._responses.pop(0) if self._responses else LLMResponse(text="Done.")


def test_watch_store_crud_and_seen_history_preservation(tmp_path: Path) -> None:
    db_file = tmp_path / "monitor.db"
    watch_store = SQLiteWatchStore(db_file)
    monitor = ResearchMonitor(watch_store=watch_store, search_fn=lambda q, n: [])

    topic = monitor.add_topic("Agentic Research", query="cat:cs.AI agents")
    assert topic.id == make_topic_id("Agentic Research")
    assert topic.query == "cat:cs.AI agents"

    # Simulate seen paper history, then update query for the same topic.
    watch_store.save_topic(topic.model_copy(update={"seen_paper_ids": ["arxiv:2501.00001"]}))
    updated = monitor.add_topic("Agentic Research", query="cat:cs.AI autonomous agents")
    assert updated.seen_paper_ids == ["arxiv:2501.00001"]
    assert updated.query == "cat:cs.AI autonomous agents"

    assert len(monitor.list_topics()) == 1
    assert monitor.get_topic(topic.id) is not None

    # Corrupt seen_paper_ids_json directly and verify graceful recovery.
    conn = sqlite3.connect(db_file)
    try:
        conn.execute("UPDATE watch_topics SET seen_paper_ids_json = '{bad' WHERE topic_id = ?", (topic.id,))
        conn.commit()
    finally:
        conn.close()

    recovered = monitor.get_topic(topic.id)
    assert recovered is not None
    assert recovered.seen_paper_ids == []

    assert monitor.remove_topic(topic.id) is True
    assert monitor.remove_topic(topic.id) is False


def test_monitor_integrates_with_arxiv_discovery_and_suppresses_duplicates(tmp_path: Path) -> None:
    feeds = [
        _atom_feed([("2501.00001v1", "Paper One"), ("2501.00002v1", "Paper Two")]),
        # Second check returns v2 of Paper One, duplicate Paper Two, and no new papers.
        _atom_feed([("2501.00001v2", "Paper One v2"), ("2501.00002v1", "Paper Two"), ("2501.00002v1", "Paper Two")]),
        # Third check returns Paper One v2 plus a genuinely new Paper Three.
        _atom_feed([("2501.00001v2", "Paper One v2"), ("2501.00003v1", "Paper Three")]),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=feeds.pop(0))

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as http_client:
        monitor = ResearchMonitor(
            watch_store=SQLiteWatchStore(tmp_path / "watch.db"),
            search_fn=lambda q, n: search_arxiv(q, max_results=n, client=http_client),
        )
        topic = monitor.add_topic("Literature Agents")

        first = monitor.check_topic(topic.id, max_results=5)
        assert [p.id for p in first.new_papers] == ["arxiv:2501.00001", "arxiv:2501.00002"]
        assert first.total_fetched == 2
        assert first.topic.last_checked is not None

        second = monitor.check_topic(topic.id, max_results=5)
        assert second.new_papers == []
        assert second.total_fetched == 3

        third = monitor.check_topic(topic.id, max_results=5)
        assert [p.id for p in third.new_papers] == ["arxiv:2501.00003"]
        assert third.topic.seen_paper_ids == [
            "arxiv:2501.00001",
            "arxiv:2501.00002",
            "arxiv:2501.00003",
        ]


def test_monitor_syncs_saved_research_interests_from_library(tmp_path: Path) -> None:
    db_file = tmp_path / "shared.db"
    library_store = SQLiteLibraryStore(db_file)
    library_store.save_paper(
        Paper(
            id="arxiv:2501.10001v1",
            title="Retrieval Augmented Verification",
            url="https://arxiv.org/abs/2501.10001v1",
        ),
        tags=["RAG", "Verification"],
    )

    monitor = ResearchMonitor(
        watch_store=SQLiteWatchStore(db_file),
        search_fn=lambda q, n: [],
    )
    synced = monitor.sync_topics_from_library(library_store, limit=5)

    assert {t.topic for t in synced} == {"RAG", "Verification"}
    assert len(monitor.list_topics()) == 2
    assert library_store.count_papers() == 1


def test_monitor_check_all_topics_isolates_per_topic_errors(tmp_path: Path) -> None:
    def flaky_search(query: str, max_results: int) -> list[Paper]:
        if "broken" in query:
            raise RuntimeError("Upstream timeout")
        return [
            Paper(
                id="arxiv:2501.20001v1",
                title="Healthy Result",
                url="https://arxiv.org/abs/2501.20001v1",
            )
        ]

    monitor = ResearchMonitor(
        watch_store=SQLiteWatchStore(tmp_path / "flaky.db"),
        search_fn=flaky_search,
    )
    monitor.add_topic("Broken Topic", query="broken query")
    monitor.add_topic("Healthy Topic", query="healthy query")

    results = monitor.check_all_topics(max_results=5)
    by_topic = {res.topic.topic: res for res in results}

    assert by_topic["Broken Topic"].error == "Upstream timeout"
    assert by_topic["Broken Topic"].new_papers == []
    assert by_topic["Healthy Topic"].error is None
    assert [p.id for p in by_topic["Healthy Topic"].new_papers] == ["arxiv:2501.20001"]


def test_monitor_module_remains_independent_of_gemini_and_agent() -> None:
    src_dir = Path(__file__).resolve().parents[1] / "src"
    code = (
        f"import sys; sys.path.insert(0, {str(src_dir)!r}); "
        "import scholarloop.monitor; "
        "assert not any(m.startswith('google.genai') for m in sys.modules); "
        "assert 'scholarloop.agent' not in sys.modules"
    )
    proc = subprocess.run([sys.executable, "-c", code], check=False, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def test_library_and_monitor_tools_in_registry_and_agent_loop(tmp_path: Path) -> None:
    db_file = tmp_path / "tools.db"
    library_store = SQLiteLibraryStore(db_file)
    watch_store = SQLiteWatchStore(db_file)

    discovered_batch = [
        Paper(
            id="arxiv:2502.30001v1",
            title="Continuous Literature Monitoring",
            abstract="Tracks newly published preprints without duplicate alerts.",
            authors=["Grace Hopper"],
            url="https://arxiv.org/abs/2502.30001v1",
        )
    ]
    monitor = ResearchMonitor(
        watch_store=watch_store,
        search_fn=lambda q, n: list(discovered_batch),
    )

    registry = build_default_registry(
        settings=Settings(db_path=db_file, max_agent_steps=4),
        store=library_store,
        monitor=monitor,
    )

    # Library tools
    save_res = registry.execute(
        "save_paper_to_library",
        {
            "paper_id": "arxiv:2502.11111v1",
            "title": "Saved Baseline Paper",
            "tags": ["Monitoring"],
        },
    )
    assert save_res.ok is True
    assert save_res.data["entry"]["paper"]["id"] == "arxiv:2502.11111"

    list_res = registry.execute("list_library_papers", {"tag": "monitoring"})
    assert list_res.ok is True
    assert list_res.data["count"] == 1

    get_res = registry.execute("get_library_paper", {"paper_id": "2502.11111v1"})
    assert get_res.ok is True
    assert get_res.data["entry"]["paper"]["title"] == "Saved Baseline Paper"

    # Sync watch topic from saved library tags
    sync_res = registry.execute("sync_watch_topics_from_library", {"limit": 5})
    assert sync_res.ok is True
    assert sync_res.data["count"] == 1

    # Add explicit watch topic & list
    add_res = registry.execute("add_watch_topic", {"topic": "Autonomous Agents"})
    assert add_res.ok is True
    list_topics_res = registry.execute("list_watch_topics", {})
    assert list_topics_res.ok is True
    assert list_topics_res.data["count"] == 2

    # Agent checks watch topics and saves new papers via check_watch_topics tool
    agent = ScholarLoopAgent(
        settings=Settings(db_path=db_file, max_agent_steps=4),
        llm=ScriptedAgentLLM(
            [
                LLMResponse(
                    tool_calls=[
                        ToolCall(
                            name="check_watch_topics",
                            args={
                                "topic_id": add_res.data["watch_topic"]["id"],
                                "max_results": 5,
                                "save_new_papers": True,
                            },
                        )
                    ]
                ),
                LLMResponse(text="Found 1 new paper on Autonomous Agents and saved it."),
            ]
        ),
        registry=registry,
    )
    run = agent.run("Check my Autonomous Agents watch topic for new papers")
    assert run.steps_taken == 2
    assert "1 new paper" in run.answer
    assert library_store.get_paper("arxiv:2502.30001") is not None

    # Second check suppresses duplicate notification
    second_check = registry.execute(
        "check_watch_topics",
        {"topic_id": add_res.data["watch_topic"]["id"], "max_results": 5},
    )
    assert second_check.ok is True
    assert second_check.data["total_new_papers"] == 0

    remove_res = registry.execute(
        "remove_watch_topic",
        {"topic_id": add_res.data["watch_topic"]["id"]},
    )
    assert remove_res.ok is True
    assert remove_res.data["removed"] is True


def test_monitor_rejects_empty_topic_and_unknown_id(tmp_path: Path) -> None:
    monitor = ResearchMonitor(
        watch_store=SQLiteWatchStore(tmp_path / "err.db"),
        search_fn=lambda q, n: [],
    )
    with pytest.raises(ValueError):
        monitor.add_topic("   ")
    with pytest.raises(ValueError):
        monitor.check_topic("topic:does-not-exist")
