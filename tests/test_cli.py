"""Tests for the expanded ScholarLoop CLI — no live API key or network required."""

from __future__ import annotations

import json

import pytest

from scholarloop.cli import main
from scholarloop.schemas import Paper


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_paper(**kwargs) -> dict:
    base = {
        "id": "arxiv:2501.00001",
        "title": "Test Paper",
        "abstract": "Abstract text.",
        "authors": ["Alice", "Bob"],
        "url": "https://arxiv.org/abs/2501.00001",
        "source": "arxiv",
        "categories": [],
    }
    base.update(kwargs)
    return base


# ---------------------------------------------------------------------------
# library list / save / get / update / remove / tags
# ---------------------------------------------------------------------------

def test_library_list_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "sl.db"))
    rc = main(["library", "list"])
    assert rc == 0


def test_library_save_get_remove(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "sl.db"))

    # save
    rc = main(["library", "save", "arxiv:2501.99999",
               "--title", "My CLI Paper",
               "--url", "https://arxiv.org/abs/2501.99999",
               "--tags", "agents", "llm"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "2501.99999" in out

    # get (JSON output)
    rc = main(["library", "get", "arxiv:2501.99999"])
    assert rc == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["paper"]["title"] == "My CLI Paper"
    assert "agents" in data["tags"]

    # remove
    rc = main(["library", "remove", "arxiv:2501.99999"])
    assert rc == 0

    # get after remove → non-zero exit
    rc = main(["library", "get", "arxiv:2501.99999"])
    assert rc != 0


def test_library_update_tags(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "sl.db"))
    main(["library", "save", "arxiv:2501.11111", "--title", "TagTest",
          "--url", "https://arxiv.org/abs/2501.11111", "--tags", "original"])

    rc = main(["library", "update", "arxiv:2501.11111",
               "--add-tags", "added", "--remove-tags", "original"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "added" in out

    # tags list
    rc = main(["library", "tags"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "added" in out


def test_library_get_nonexistent(tmp_path, monkeypatch):
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "sl.db"))
    rc = main(["library", "get", "arxiv:9999.00000"])
    assert rc != 0


def test_library_remove_nonexistent(tmp_path, monkeypatch):
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "sl.db"))
    rc = main(["library", "remove", "arxiv:9999.00000"])
    assert rc != 0


# ---------------------------------------------------------------------------
# watch add / list / check / remove / sync
# ---------------------------------------------------------------------------

def test_watch_add_list_remove(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "sl.db"))

    rc = main(["watch", "add", "autonomous agents", "--query", "autonomous agents LLM"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "autonomous agents" in out

    rc = main(["watch", "list"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "autonomous agents" in out

    # extract topic_id from list output (first column)
    topic_id = [line.split()[0] for line in out.splitlines() if "autonomous" in line][0]

    rc = main(["watch", "remove", topic_id])
    assert rc == 0

    # list should now be empty
    main(["watch", "list"])
    out = capsys.readouterr().out
    assert "No monitored topics" in out or topic_id not in out


def test_watch_remove_nonexistent(tmp_path, monkeypatch):
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "sl.db"))
    rc = main(["watch", "remove", "nonexistent-topic-id"])
    assert rc != 0


def test_watch_check_no_topics(tmp_path, monkeypatch, capsys):
    """check with no topics registered should not crash."""
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "sl.db"))
    # No real network — with no topics there's nothing to check
    rc = main(["watch", "check"])
    assert rc == 0


def test_watch_sync_from_empty_library(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "sl.db"))
    rc = main(["watch", "sync"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "No new topics" in out


def test_watch_sync_from_library_with_tags(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SCHOLARLOOP_DB_PATH", str(tmp_path / "sl.db"))
    # First save a paper with tags
    main(["library", "save", "arxiv:2501.55555",
          "--title", "Agent Paper", "--url", "https://arxiv.org/abs/2501.55555",
          "--tags", "multiagent"])
    capsys.readouterr()  # discard

    rc = main(["watch", "sync", "--limit", "5"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "multiagent" in out


# ---------------------------------------------------------------------------
# _harvest_papers in loop.py
# ---------------------------------------------------------------------------

def test_harvest_papers_all_shapes():
    """_harvest_papers correctly extracts Paper objects from all tool result shapes."""
    from scholarloop.agent.loop import _harvest_papers

    p1 = _make_paper(id="arxiv:0001.00001", title="Discovery Paper")
    p2 = _make_paper(id="arxiv:0001.00002", title="Library Single Paper")
    p3 = _make_paper(id="arxiv:0001.00003", title="Library List Paper")
    p4 = _make_paper(id="arxiv:0001.00004", title="Monitor New Paper")

    # Shape 1: "papers" list
    data1 = {"papers": [p1]}
    result1 = _harvest_papers(data1)
    assert len(result1) == 1
    assert result1[0].id == "arxiv:0001.00001"

    # Shape 2: single "entry" with nested "paper"
    data2 = {"entry": {"paper": p2, "tags": [], "saved_at": "2024-01-01"}}
    result2 = _harvest_papers(data2)
    assert len(result2) == 1
    assert result2[0].id == "arxiv:0001.00002"

    # Shape 3: "entries" list
    data3 = {"entries": [{"paper": p3, "tags": [], "saved_at": "2024-01-01"}]}
    result3 = _harvest_papers(data3)
    assert len(result3) == 1
    assert result3[0].id == "arxiv:0001.00003"

    # Shape 4: check_watch_topics results
    data4 = {
        "results": [
            {
                "topic": {"id": "t1", "topic": "agents", "query": "agents", "seen_paper_ids": []},
                "new_papers": [p4],
                "total_fetched": 1,
                "checked_at": "2024-01-01T00:00:00Z",
            }
        ]
    }
    result4 = _harvest_papers(data4)
    assert len(result4) == 1
    assert result4[0].id == "arxiv:0001.00004"

    # Combined: all four shapes in one dict
    data_all = {
        "papers": [p1],
        "entry": {"paper": p2, "tags": [], "saved_at": "2024-01-01"},
        "entries": [{"paper": p3, "tags": [], "saved_at": "2024-01-01"}],
        "results": [
            {
                "topic": {"id": "t1", "topic": "x", "query": "x", "seen_paper_ids": []},
                "new_papers": [p4],
                "total_fetched": 1,
                "checked_at": "2024-01-01T00:00:00Z",
            }
        ],
    }
    all_papers = _harvest_papers(data_all)
    assert len(all_papers) == 4
    ids = {p.id for p in all_papers}
    assert ids == {
        "arxiv:0001.00001",
        "arxiv:0001.00002",
        "arxiv:0001.00003",
        "arxiv:0001.00004",
    }


def test_harvest_papers_tolerates_malformed():
    """_harvest_papers silently skips entries that cannot be validated."""
    from scholarloop.agent.loop import _harvest_papers

    good = _make_paper(id="arxiv:9999.00001", title="Good Paper")
    data = {
        "papers": [{"not": "a paper"}, good],
        "entry": {"paper": {"also": "broken"}},
        "entries": [{"no_paper_key": True}],
        "results": [{"new_papers": [{"bad": "shape"}]}],
    }
    result = _harvest_papers(data)
    assert len(result) == 1
    assert result[0].id == "arxiv:9999.00001"


def test_topic_watcher_protocol_return_type():
    """TopicWatcher.check_topic return annotation is WatchCheckResult (not list[Paper])."""
    import typing
    from scholarloop.monitor.watcher import TopicWatcher, WatchCheckResult

    # With `from __future__ import annotations`, annotations are stored as strings.
    # Use typing.get_type_hints() to resolve them back to actual types.
    hints = typing.get_type_hints(TopicWatcher.check_topic)
    assert hints.get("return") is WatchCheckResult, (
        f"TopicWatcher.check_topic should return WatchCheckResult, got {hints.get('return')}"
    )
