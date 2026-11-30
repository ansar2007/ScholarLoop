"""Offline tests for the ScholarLoop FastAPI backend facade."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from scholarloop.agent.llm import LLMResponse, ToolCall
from scholarloop.agent.loop import ScholarLoopAgent
from scholarloop.agent.tools import build_default_registry
from scholarloop.analysis.analyzer import GeminiPaperAnalyzer
from scholarloop.api.dependencies import (
    build_service_container,
    get_agent,
    get_analyzer,
    get_library_store,
    get_monitor,
    get_service_container,
    get_settings,
)
from scholarloop.api.main import create_app
from scholarloop.config import Settings
from scholarloop.monitor.store import SQLiteWatchStore
from scholarloop.monitor.watcher import ResearchMonitor
from scholarloop.schemas import Paper
from scholarloop.storage.sqlite import SQLiteLibraryStore


class _ScriptedLLM:
    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)

    def generate(
        self,
        contents: list[Any],
        system_instruction: str,
        tool_declarations: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        if not self._responses:
            raise AssertionError("No scripted LLM responses remaining")
        return self._responses.pop(0)


@pytest.fixture()
def api_env(tmp_path):
    """Build an isolated FastAPI TestClient backed by tmp_path SQLite stores."""
    db_path = tmp_path / "api_test.db"
    settings = Settings(gemini_api_key=None, db_path=db_path)
    library_store = SQLiteLibraryStore(db_path)
    watch_store = SQLiteWatchStore(db_path)

    sample_papers = [
        Paper(
            id="arxiv:2501.00001",
            source="arxiv",
            title="Autonomous Research Agents",
            authors=["Ada Lovelace"],
            abstract="Agents that discover and analyze academic literature.",
            published="2025-01-10T00:00:00Z",
            url="https://arxiv.org/abs/2501.00001",
            pdf_url="https://arxiv.org/pdf/2501.00001",
            categories=["cs.AI"],
        )
    ]

    monitor = ResearchMonitor(
        watch_store=watch_store,
        search_fn=lambda query, max_results: sample_papers[:max_results],
    )

    analysis_json = json.dumps(
        {
            "summary": "Explores autonomous agents for literature discovery.",
            "research_objectives": ["Automate paper screening"],
            "methodology": "Tool-augmented LLM loop",
            "key_findings": ["Improves recall on recent preprints"],
            "limitations": "Evaluated on arXiv abstracts only",
            "research_implications": "Useful for continuous monitoring",
            "relevance_score": 0.92,
            "relevance_justification": "Directly aligned with autonomous research agents.",
            "tags": ["agents", "literature-review"],
        }
    )
    analyzer_llm = _ScriptedLLM([LLMResponse(text=analysis_json)])
    analyzer = GeminiPaperAnalyzer(settings=settings, llm=analyzer_llm)

    registry = build_default_registry(
        settings=settings,
        analyzer=analyzer,
        store=library_store,
        monitor=monitor,
    )
    agent_llm = _ScriptedLLM(
        [
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        name="list_library_papers",
                        args={"limit": 5},
                    )
                ]
            ),
            LLMResponse(text="Found 0 saved papers in the library."),
        ]
    )
    agent = ScholarLoopAgent(settings=settings, llm=agent_llm, registry=registry)

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_library_store] = lambda: library_store
    app.dependency_overrides[get_monitor] = lambda: monitor
    app.dependency_overrides[get_analyzer] = lambda: analyzer
    app.dependency_overrides[get_agent] = lambda: agent

    with TestClient(app) as client:
        yield client, app, library_store, monitor, settings


def test_root_and_health_endpoints(api_env):
    client, *_ = api_env
    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json()["status"] == "running"

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "healthy", "service": "ScholarLoop API"}


def test_shared_service_container_reuses_instances(tmp_path, monkeypatch):
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "singleton.db"))
    get_service_container.cache_clear()
    try:
        c1 = get_service_container()
        c2 = get_service_container()
        assert c1 is c2
        assert c1.agent is c2.agent
        assert c1.library_store is c2.library_store
        assert c1.monitor is c2.monitor
        assert c1.analyzer is c2.analyzer
    finally:
        get_service_container.cache_clear()


def test_research_endpoint_returns_agent_result_and_validates(api_env):
    client, *_ = api_env
    resp = client.post("/research", json={"goal": "Check my saved papers"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["goal"] == "Check my saved papers"
    assert body["answer"] == "Found 0 saved papers in the library."
    assert body["steps_taken"] == 2

    empty_resp = client.post("/research", json={"goal": "   "})
    assert empty_resp.status_code == 422


def test_research_and_analyze_handle_missing_gemini_credentials(tmp_path):
    settings = Settings(gemini_api_key=None, db_path=tmp_path / "nokey.db")
    container = build_service_container(settings)
    app = create_app()
    app.dependency_overrides[get_service_container] = lambda: container

    with TestClient(app) as client:
        r1 = client.post("/research", json={"goal": "Find agent papers"})
        assert r1.status_code == 503
        assert "not configured" in r1.json()["detail"].lower()

        r2 = client.post(
            "/papers/analyze",
            json={
                "research_goal": "Evaluate relevance",
                "paper_id": "arxiv:2501.00001",
                "title": "Agent Paper",
                "abstract": "Some abstract",
            },
        )
        assert r2.status_code == 503
        assert "not configured" in r2.json()["detail"].lower()


def test_papers_search_endpoint(api_env, monkeypatch):
    client, *_ = api_env
    fake_papers = [
        Paper(
            id="arxiv:2502.00010",
            title="Search Result Paper",
            authors=["Grace Hopper"],
            abstract="Paper abstract",
            url="https://arxiv.org/abs/2502.00010",
        )
    ]
    monkeypatch.setattr(
        "scholarloop.api.routes.papers.search_arxiv",
        lambda query, max_results, timeout: fake_papers,
    )

    resp = client.get("/papers/search", params={"query": "agents", "max_results": 3})
    assert resp.status_code == 200
    data = resp.json()
    assert data["count"] == 1
    assert data["papers"][0]["id"] == "arxiv:2502.00010"

    bad_resp = client.get("/papers/search", params={"query": "   "})
    assert bad_resp.status_code == 422

    def _fail_search(query, max_results, timeout):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr("scholarloop.api.routes.papers.search_arxiv", _fail_search)
    err_resp = client.get("/papers/search", params={"query": "agents"})
    assert err_resp.status_code == 502


def test_papers_analyze_inline_and_library_lookup(api_env):
    client, _, library_store, *_ = api_env

    # 1. Missing library paper without inline metadata -> 404
    missing = client.post(
        "/papers/analyze",
        json={"research_goal": "Check relevance", "paper_id": "arxiv:9999.99999"},
    )
    assert missing.status_code == 404

    # 2. Inline metadata -> analyzes and saves to library
    resp = client.post(
        "/papers/analyze",
        json={
            "research_goal": "Autonomous research agents",
            "paper_id": "arxiv:2501.00001",
            "title": "Autonomous Research Agents",
            "abstract": "Agents that discover and analyze academic literature.",
            "url": "https://arxiv.org/abs/2501.00001",
            "save_to_library": True,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["saved_to_library"] is True
    assert body["analysis"]["paper_id"] == "arxiv:2501.00001"
    assert body["analysis"]["relevance_score"] == pytest.approx(0.92)
    assert library_store.get_paper("arxiv:2501.00001") is not None


def test_library_crud_and_slash_paper_ids(api_env):
    client, *_ = api_env

    # Create with legacy arXiv ID containing a slash
    save_resp = client.post(
        "/library",
        json={
            "id": "arxiv:cs.AI/0601001",
            "title": "Legacy AI Paper",
            "abstract": "Classic paper",
            "authors": ["Alan Turing"],
            "tags": ["classic", "ai"],
        },
    )
    assert save_resp.status_code == 201
    saved = save_resp.json()
    assert saved["paper"]["id"] == "arxiv:cs.AI/0601001"

    # List with tag filter
    list_resp = client.get("/library", params={"tag": "classic"})
    assert list_resp.status_code == 200
    assert list_resp.json()["count"] == 1

    # Retrieve by slash-containing ID
    get_resp = client.get("/library/arxiv:cs.AI/0601001")
    assert get_resp.status_code == 200
    assert get_resp.json()["paper"]["title"] == "Legacy AI Paper"

    # Update by slash-containing ID
    put_resp = client.put(
        "/library/arxiv:cs.AI/0601001",
        json={"title": "Updated Legacy AI Paper", "add_tags": ["updated"]},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["paper"]["title"] == "Updated Legacy AI Paper"
    assert "updated" in put_resp.json()["tags"]

    # Delete by slash-containing ID
    del_resp = client.delete("/library/arxiv:cs.AI/0601001")
    assert del_resp.status_code == 200
    assert del_resp.json()["removed"] is True

    # Confirm 404 after delete
    assert client.get("/library/arxiv:cs.AI/0601001").status_code == 404
    assert client.delete("/library/arxiv:cs.AI/0601001").status_code == 404


def test_monitoring_endpoints_lifecycle(api_env):
    client, _, library_store, *_ = api_env

    # Initially empty
    list_empty = client.get("/monitor/topics")
    assert list_empty.status_code == 200
    assert list_empty.json()["count"] == 0

    # Create topic
    create_resp = client.post(
        "/monitor/topics",
        json={"topic": "AI Agents", "query": "autonomous agents"},
    )
    assert create_resp.status_code == 201
    topic_id = create_resp.json()["id"]

    # List topics
    list_resp = client.get("/monitor/topics")
    assert list_resp.status_code == 200
    assert list_resp.json()["count"] == 1

    # Check topic and save new papers
    check_resp = client.post(
        "/monitor/check",
        json={"topic_id": topic_id, "max_results": 5, "save_new_papers": True},
    )
    assert check_resp.status_code == 200
    check_data = check_resp.json()
    assert check_data["topics_checked"] == 1
    assert check_data["total_new_papers"] == 1
    assert library_store.get_paper("arxiv:2501.00001") is not None

    # Second check suppresses duplicate
    second_check = client.post("/monitor/check", json={"topic_id": topic_id})
    assert second_check.status_code == 200
    assert second_check.json()["total_new_papers"] == 0

    # Unknown topic_id -> 404
    missing_check = client.post("/monitor/check", json={"topic_id": "topic:does-not-exist"})
    assert missing_check.status_code == 404


def test_research_upstream_llm_failure_returns_502(tmp_path):
    db_path = tmp_path / "fail_research.db"
    settings = Settings(gemini_api_key=None, db_path=db_path)
    library_store = SQLiteLibraryStore(db_path)
    watch_store = SQLiteWatchStore(db_path)
    monitor = ResearchMonitor(watch_store=watch_store, search_fn=lambda q, m: [])

    class _FailingLLM:
        def generate(self, contents, system_instruction, tool_declarations=None):
            raise RuntimeError("Upstream Gemini 500 internal error")

    llm = _FailingLLM()
    analyzer = GeminiPaperAnalyzer(settings=settings, llm=llm)
    registry = build_default_registry(
        settings=settings,
        analyzer=analyzer,
        store=library_store,
        monitor=monitor,
    )
    agent = ScholarLoopAgent(settings=settings, llm=llm, registry=registry)

    app = create_app()
    app.dependency_overrides[get_agent] = lambda: agent

    with TestClient(app) as client:
        resp = client.post("/research", json={"goal": "Find recent agent papers"})
        assert resp.status_code == 502
        assert "upstream" in resp.json()["detail"].lower()


def test_papers_search_malformed_xml_returns_502(api_env, monkeypatch):
    import xml.etree.ElementTree as ET

    client, *_ = api_env

    def _malformed_xml(query, max_results, timeout):
        raise ET.ParseError("syntax error: line 1, column 0")

    monkeypatch.setattr("scholarloop.api.routes.papers.search_arxiv", _malformed_xml)
    resp = client.get("/papers/search", params={"query": "agents"})
    assert resp.status_code == 502
    assert "syntax error" not in resp.json()["detail"]


def test_papers_analyze_saved_paper_and_error_paths(api_env, tmp_path):
    client, app, library_store, _, settings = api_env

    # Pre-save a paper in the library
    library_store.save_paper(
        {
            "id": "arxiv:2501.12345",
            "title": "Saved Paper For Analysis",
            "abstract": "Detailed abstract of the saved paper.",
            "authors": ["Claude Shannon"],
            "url": "https://arxiv.org/abs/2501.12345",
        },
        tags=["information-theory"],
    )

    # 1. Analyze using saved paper_id without inline metadata
    resp = client.post(
        "/papers/analyze",
        json={
            "research_goal": "Assess relevance to communication agents",
            "paper_id": "arxiv:2501.12345",
            "save_to_library": True,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["saved_to_library"] is True
    assert body["analysis"]["paper_id"] == "arxiv:2501.12345"
    stored = library_store.get_paper("arxiv:2501.12345")
    assert stored is not None
    assert stored.analysis is not None
    assert "information-theory" in stored.tags

    # 2. Missing title and abstract -> 422
    missing_content = client.post(
        "/papers/analyze",
        json={
            "research_goal": "Assess relevance",
            "url": "https://arxiv.org/abs/2501.00099",
        },
    )
    assert missing_content.status_code == 422

    # 3. Malformed LLM output -> 502 without leaking raw output
    malformed_analyzer = GeminiPaperAnalyzer(
        settings=settings,
        llm=_ScriptedLLM([LLMResponse(text="not valid json at all")]),
    )
    app.dependency_overrides[get_analyzer] = lambda: malformed_analyzer
    malformed_resp = client.post(
        "/papers/analyze",
        json={
            "research_goal": "Assess relevance",
            "paper_id": "arxiv:2501.12345",
        },
    )
    assert malformed_resp.status_code == 502
    assert "not valid json" not in malformed_resp.json()["detail"]


def test_library_trailing_slash_limit_and_missing_update(api_env):
    client, *_ = api_env

    for idx in range(3):
        client.post(
            "/library",
            json={
                "id": f"arxiv:2501.0001{idx}",
                "title": f"Paper {idx}",
            },
        )

    # Trailing slash GET /library/ behaves consistently with GET /library
    slash_resp = client.get("/library/")
    assert slash_resp.status_code == 200
    assert slash_resp.json()["count"] == 3

    # Limit parameter
    limited_resp = client.get("/library", params={"limit": 2})
    assert limited_resp.status_code == 200
    assert limited_resp.json()["count"] == 2
    assert len(limited_resp.json()["entries"]) == 2

    # PUT /library/{paper_id} for missing paper -> 404
    missing_put = client.put(
        "/library/arxiv:9999.99999",
        json={"title": "Does Not Exist"},
    )
    assert missing_put.status_code == 404


def test_monitor_check_all_topics_and_no_body(api_env):
    client, *_ = api_env

    client.post("/monitor/topics", json={"topic": "Topic One", "query": "agents"})
    client.post("/monitor/topics", json={"topic": "Topic Two", "query": "reasoning"})

    # Check with topic_id=None
    check_all = client.post("/monitor/check", json={"topic_id": None, "max_results": 5})
    assert check_all.status_code == 200
    data = check_all.json()
    assert data["topics_checked"] == 2
    assert data["total_new_papers"] == 2

    # Check with no request body at all (uses default CheckWatchTopicsRequest)
    no_body = client.post("/monitor/check")
    assert no_body.status_code == 200
    no_body_data = no_body.json()
    assert no_body_data["topics_checked"] == 2
    assert no_body_data["total_new_papers"] == 0


def test_error_classification_and_safe_logging(api_env, caplog):
    import logging
    from google.genai import errors as genai_errors

    client, app, _, _, settings = api_env
    secret_canary = "AIzaSyCANARY_DO_NOT_LOG_OR_EXPOSE"

    class _UpstreamAPIErrorLLM:
        def generate(self, contents, system_instruction, tool_declarations=None):
            raise genai_errors.APIError(
                429,
                {"error": {"message": f"Quota exceeded for key {secret_canary}"}},
            )

    # 1. Upstream Gemini APIError -> category=upstream_gemini_api_error, status=429
    api_err_analyzer = GeminiPaperAnalyzer(settings=settings, llm=_UpstreamAPIErrorLLM())
    app.dependency_overrides[get_analyzer] = lambda: api_err_analyzer

    with caplog.at_level(logging.WARNING, logger="scholarloop.api.routes.papers"):
        resp = client.post(
            "/papers/analyze",
            json={
                "research_goal": "Assess relevance",
                "paper_id": "arxiv:2501.00001",
                "title": "Test Paper",
                "abstract": "Test abstract",
            },
        )
    assert resp.status_code == 502
    assert resp.json()["detail"] == "Paper analysis failed due to an upstream LLM error."
    assert secret_canary not in resp.text
    assert any(
        "category=upstream_gemini_api_error" in rec.message
        and "exc_class=APIError" in rec.message
        and "upstream_status=429" in rec.message
        and secret_canary not in rec.message
        for rec in caplog.records
    )

    caplog.clear()

    # 2. Malformed structured output -> category=invalid_structured_output
    malformed_analyzer = GeminiPaperAnalyzer(
        settings=settings,
        llm=_ScriptedLLM([LLMResponse(text=f"not-json-{secret_canary}")]),
    )
    app.dependency_overrides[get_analyzer] = lambda: malformed_analyzer

    with caplog.at_level(logging.WARNING, logger="scholarloop.api.routes.papers"):
        resp2 = client.post(
            "/papers/analyze",
            json={
                "research_goal": "Assess relevance",
                "paper_id": "arxiv:2501.00001",
                "title": "Test Paper",
                "abstract": "Test abstract",
            },
        )
    assert resp2.status_code == 502
    assert resp2.json()["detail"] == "Paper analysis failed due to malformed or incomplete model output."
    assert secret_canary not in resp2.text
    assert any(
        "category=invalid_structured_output" in rec.message
        and "upstream_status=None" in rec.message
        and secret_canary not in rec.message
        for rec in caplog.records
    )

    caplog.clear()

    # 3. Research agent upstream APIError -> category=upstream_agent_error, status=429
    failing_agent = ScholarLoopAgent(settings=settings, llm=_UpstreamAPIErrorLLM())
    app.dependency_overrides[get_agent] = lambda: failing_agent

    with caplog.at_level(logging.WARNING, logger="scholarloop.api.routes.research"):
        resp3 = client.post("/research", json={"goal": "Find papers"})
    assert resp3.status_code == 502
    assert secret_canary not in resp3.text
    assert any(
        "category=upstream_agent_error" in rec.message
        and "exc_class=APIError" in rec.message
        and "upstream_status=429" in rec.message
        and secret_canary not in rec.message
        for rec in caplog.records
    )
