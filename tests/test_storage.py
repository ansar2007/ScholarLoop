"""Unit tests for SQLiteLibraryStore using temporary databases."""

from __future__ import annotations

import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from scholarloop.schemas import Paper, PaperAnalysis
from scholarloop.storage import SQLiteLibraryStore, canonicalize_paper_id


def _make_paper(
    paper_id: str = "arxiv:2501.01234v1",
    title: str = "Autonomous Research Loops",
    abstract: str = "A modular study on scholarly discovery.",
) -> Paper:
    return Paper(
        id=paper_id,
        source="arxiv",
        title=title,
        authors=["Ada Lovelace", "Alan Turing"],
        abstract=abstract,
        published="2025-01-03T12:00:00Z",
        url=f"https://arxiv.org/abs/{paper_id.removeprefix('arxiv:')}",
        pdf_url=f"https://arxiv.org/pdf/{paper_id.removeprefix('arxiv:')}",
        categories=["cs.AI", "cs.IR"],
        doi="10.1000/scholarloop.1",
    )


def test_save_and_retrieve_paper(tmp_path: Path) -> None:
    db_file = tmp_path / "library.db"
    store = SQLiteLibraryStore(db_file)

    paper = _make_paper("arxiv:2501.01234v1")
    saved = store.save_paper(paper, tags=["Agents", "Literature"])

    assert saved.paper.id == "arxiv:2501.01234"
    assert saved.tags == ["Agents", "Literature"]
    assert store.count_papers() == 1

    fetched_canonical = store.get_paper("arxiv:2501.01234")
    fetched_versioned = store.get_paper("arxiv:2501.01234v1")
    fetched_bare = store.get_paper("2501.01234v2")

    assert fetched_canonical is not None
    assert fetched_versioned is not None
    assert fetched_bare is not None
    assert fetched_canonical.paper.title == "Autonomous Research Loops"
    assert fetched_canonical.paper.authors == ["Ada Lovelace", "Alan Turing"]
    assert fetched_canonical.paper.doi == "10.1000/scholarloop.1"


def test_prevents_duplicates_across_arxiv_id_variants(tmp_path: Path) -> None:
    store = SQLiteLibraryStore(tmp_path / "dedup.db")

    analysis = PaperAnalysis(
        paper_id="arxiv:2501.01234",
        summary="Strong agent architecture.",
        key_findings=["Modular tools reduce coupling."],
        relevance_score=0.95,
        tags=["agents"],
    )

    store.save_paper(_make_paper("arxiv:2501.01234v1"), analysis=analysis, tags=["agents"])
    store.save_paper(
        _make_paper("arxiv:2501.01234v2", title="Autonomous Research Loops (Revised)"),
        analysis=None,
        tags=["Agents", "survey"],
    )
    store.save_paper(
        {
            "id": "https://arxiv.org/abs/2501.01234v3",
            "title": "Autonomous Research Loops (Revised)",
        },
        tags=["2025"],
    )

    assert store.count_papers() == 1
    entry = store.get_paper("2501.01234")
    assert entry is not None
    assert entry.paper.title == "Autonomous Research Loops (Revised)"
    assert entry.paper.authors == ["Ada Lovelace", "Alan Turing"]
    assert entry.analysis is not None
    assert entry.analysis.summary == "Strong agent architecture."
    assert entry.tags == ["agents", "survey", "2025"]


def test_list_filter_and_delete_papers(tmp_path: Path) -> None:
    store = SQLiteLibraryStore(tmp_path / "list.db")

    store.save_paper(_make_paper("arxiv:2501.00001v1", title="Paper One"), tags=["llm"])
    store.save_paper(_make_paper("arxiv:2501.00002v1", title="Paper Two"), tags=["rag", "llm"])
    store.save_paper(_make_paper("arxiv:2501.00003v1", title="Paper Three"), tags=["vision"])

    all_papers = store.list_papers()
    assert len(all_papers) == 3

    llm_papers = store.list_papers(tag="LLM")
    assert {p.paper.id for p in llm_papers} == {"arxiv:2501.00001", "arxiv:2501.00002"}

    limited = store.list_papers(limit=2)
    assert len(limited) == 2

    assert store.delete_paper("arxiv:2501.00002v1") is True
    assert store.delete_paper("arxiv:2501.00002") is False
    assert store.count_papers() == 2


def test_handles_missing_and_malformed_metadata_gracefully(tmp_path: Path) -> None:
    db_file = tmp_path / "malformed.db"
    store = SQLiteLibraryStore(db_file)

    entry = store.save_paper(
        {
            "id": "  2502.99999v1 ",
            "title": "   ",
            "authors": "Alice, , Bob, Alice",
            "abstract": None,
            "categories": ["cs.CL", "", None],
            "url": "",
        },
        tags=["", "  nlp  ", "NLP"],
    )

    assert entry.paper.id == "arxiv:2502.99999"
    assert entry.paper.title == "Untitled Paper (arxiv:2502.99999)"
    assert entry.paper.authors == ["Alice", "Bob"]
    assert entry.paper.abstract == ""
    assert entry.paper.url == "https://arxiv.org/abs/2502.99999"
    assert entry.paper.pdf_url == "https://arxiv.org/pdf/2502.99999"
    assert entry.paper.categories == ["cs.CL"]
    assert entry.tags == ["nlp"]

    # Corrupt JSON columns directly in SQLite and verify reads still succeed gracefully.
    conn = sqlite3.connect(db_file)
    try:
        conn.execute(
            """
            UPDATE papers
            SET authors_json = '{bad-json',
                categories_json = 'not-a-list',
                tags_json = '12345',
                analysis_json = '{"paper_id": "x", "relevance_score": 999}'
            WHERE paper_id = ?
            """,
            ("arxiv:2502.99999",),
        )
        conn.commit()
    finally:
        conn.close()

    recovered = store.get_paper("arxiv:2502.99999")
    assert recovered is not None
    assert recovered.paper.authors == []
    assert recovered.paper.categories == []
    assert recovered.tags == []
    assert recovered.analysis is None

    with pytest.raises(ValueError):
        store.save_paper({"title": "Missing ID and URL"})


def test_canonicalize_old_and_new_arxiv_ids() -> None:
    assert canonicalize_paper_id("2401.12345v2") == "arxiv:2401.12345"
    assert canonicalize_paper_id("cs/0601001v1") == "arxiv:cs/0601001"
    assert canonicalize_paper_id("https://arxiv.org/pdf/2401.12345v3.pdf") == "arxiv:2401.12345"


def test_update_paper_metadata_and_tags_preserves_analysis(tmp_path: Path) -> None:
    store = SQLiteLibraryStore(tmp_path / "update.db")
    analysis = PaperAnalysis(
        paper_id="arxiv:2501.01234",
        summary="Preserved analysis summary.",
        key_findings=["Key finding A"],
        relevance_score=0.88,
        tags=["agents"],
    )
    saved = store.save_paper(_make_paper("arxiv:2501.01234v1"), analysis=analysis, tags=["Agents", "Survey"])

    updated = store.update_paper(
        "2501.01234v2",
        title="Autonomous Research Loops (2nd Ed.)",
        doi="10.1000/updated.doi",
        add_tags=["Evaluation", "agents"],
        remove_tags=["survey"],
    )
    assert updated is not None
    assert updated.paper.title == "Autonomous Research Loops (2nd Ed.)"
    assert updated.paper.doi == "10.1000/updated.doi"
    assert updated.paper.authors == ["Ada Lovelace", "Alan Turing"]
    assert updated.tags == ["Agents", "Evaluation"]
    assert updated.analysis is not None
    assert updated.analysis.summary == "Preserved analysis summary."
    assert updated.saved_at == saved.saved_at

    # Full tag replacement and list_tags()
    replaced = store.update_paper("arxiv:2501.01234", tags=["Core", "LLM"])
    assert replaced is not None
    assert replaced.tags == ["Core", "LLM"]
    assert store.list_tags() == ["Core", "LLM"]

    assert store.update_paper("arxiv:9999.99999", title="Missing") is None
    with pytest.raises(ValueError):
        store.update_paper("arxiv:2501.01234", title="   ")


def test_storage_module_remains_independent_of_gemini_and_agent() -> None:
    src_dir = Path(__file__).resolve().parents[1] / "src"
    code = (
        f"import sys; sys.path.insert(0, {str(src_dir)!r}); "
        "import scholarloop.storage; "
        "assert not any(m.startswith('google.genai') for m in sys.modules); "
        "assert 'scholarloop.agent' not in sys.modules"
    )
    proc = subprocess.run([sys.executable, "-c", code], check=False, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
