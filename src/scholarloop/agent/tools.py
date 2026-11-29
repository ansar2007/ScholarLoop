"""Modular tool registry for the ScholarLoop agent."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from scholarloop.analysis.analyzer import GeminiPaperAnalyzer
from scholarloop.config import Settings
from scholarloop.discovery.arxiv import search_arxiv
from scholarloop.discovery.openalex import search_openalex
from scholarloop.schemas import ToolResult
from scholarloop.storage.sqlite import SQLiteLibraryStore
from scholarloop.storage.store import LibraryStore


@dataclass(slots=True)
class RegisteredTool:
    """Metadata and callable handler for one agent tool."""

    name: str
    description: str
    parameters_json_schema: dict[str, Any]
    handler: Callable[..., Any]


class ToolRegistry:
    """Registry allowing each ScholarLoop module to expose tools cleanly."""

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters_json_schema: dict[str, Any],
        handler: Callable[..., Any],
    ) -> None:
        """Register or replace a named tool."""
        self._tools[name] = RegisteredTool(
            name=name,
            description=description,
            parameters_json_schema=parameters_json_schema,
            handler=handler,
        )

    def declarations(self) -> list[dict[str, Any]]:
        """Return Gemini-compatible function declaration dicts."""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters_json_schema": tool.parameters_json_schema,
            }
            for tool in self._tools.values()
        ]

    def execute(self, name: str, args: dict[str, Any] | None = None) -> ToolResult:
        """Execute a registered tool safely and return a `ToolResult` envelope."""
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(tool_name=name, ok=False, error=f"Unknown tool: {name}")

        try:
            data = tool.handler(**(args or {}))
            return ToolResult(tool_name=name, ok=True, data=data)
        except Exception as exc:  # noqa: BLE001 — surface tool failures back to the agent cleanly
            return ToolResult(tool_name=name, ok=False, error=str(exc))


def build_default_registry(
    settings: Settings,
    analyzer: GeminiPaperAnalyzer | None = None,
    store: LibraryStore | None = None,
) -> ToolRegistry:
    """Create the default MVP tool registry."""
    registry = ToolRegistry()
    active_analyzer = analyzer or GeminiPaperAnalyzer(settings)

    def _get_store() -> LibraryStore:
        return store if store is not None else SQLiteLibraryStore(settings.db_path)

    def search_arxiv_papers(query: str, max_results: int = 5) -> dict[str, Any]:
        papers = search_arxiv(
            query=query,
            max_results=max_results,
            timeout=settings.request_timeout,
        )
        return {
            "source_trust": "untrusted_external_metadata",
            "count": len(papers),
            "papers": [paper.model_dump() for paper in papers],
        }

    def search_openalex_papers(
        query: str,
        max_results: int = 5,
    ) -> dict[str, Any]:
        papers = search_openalex(
            query=query,
            max_results=max_results,
            timeout=settings.request_timeout,
        )

        return {
            "source_trust": "untrusted_external_metadata",
            "count": len(papers),
            "papers": [paper.model_dump() for paper in papers],
        }

    def analyze_paper(
        research_goal: str,
        paper_id: str | None = None,
        title: str | None = None,
        abstract: str | None = None,
        authors: list[str] | None = None,
        url: str | None = None,
        published: str | None = None,
        categories: list[str] | None = None,
        save_to_library: bool = True,
    ) -> dict[str, Any]:
        active_store = _get_store() if (save_to_library or (paper_id and not title and not abstract)) else None
        paper_input: Any

        if paper_id and not title and not abstract and active_store is not None:
            stored = active_store.get_paper(paper_id)
            if stored is None:
                raise ValueError(
                    f"Paper '{paper_id}' was not found in the library; provide title/abstract or search first."
                )
            paper_input = stored.paper
        else:
            paper_input = {
                "id": paper_id or url or "",
                "title": title or "",
                "abstract": abstract or "",
                "authors": authors or [],
                "url": url or "",
                "published": published,
                "categories": categories or [],
            }

        analysis = active_analyzer.analyze(paper_input, research_goal=research_goal)
        saved = False
        if save_to_library and active_store is not None:
            active_store.save_paper(paper_input, analysis=analysis, tags=analysis.tags)
            saved = True

        return {
            "saved_to_library": saved,
            "analysis": analysis.model_dump(),
        }

    registry.register(
        name="search_arxiv_papers",
        description=(
            "Search arXiv for academic papers matching a topic or query string. "
            "Returns paper titles, authors, abstracts, publication dates, and URLs."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Topic, keywords, or arXiv query (e.g. 'cat:cs.AI retrieval').",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of papers to retrieve (1 to 20).",
                    "minimum": 1,
                    "maximum": 20,
                },
            },
            "required": ["query"],
        },
        handler=search_arxiv_papers,
    )

    registry.register(
        name="search_openalex_papers",
        description=(
            "Search OpenAlex for academic works matching a topic or query. "
            "Returns paper titles, authors, abstracts, publication dates, and URLs."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Topic or keywords to search for.",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of results to retrieve (1 to 20).",
                    "minimum": 1,
                    "maximum": 20,
                },
            },
            "required": ["query"],
        },
        handler=search_openalex_papers,
    )

    registry.register(
        name="analyze_paper",
        description=(
            "Perform structured Gemini analysis of an academic paper against a research goal "
            "(overview, objectives, methodology, key findings, limitations, implications, and relevance score). "
            "Can analyze inline metadata or look up an already-saved paper by paper_id, and optionally save to the library."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "research_goal": {
                    "type": "string",
                    "description": "The user's research question or goal to evaluate relevance against.",
                },
                "paper_id": {
                    "type": "string",
                    "description": (
                        "Canonical paper ID (e.g. 'arxiv:2501.01234' or 'openalex:W4232533539')."
                    ),
                },
                "title": {
                    "type": "string",
                    "description": "Paper title (required if not already saved in library).",
                },
                "abstract": {
                    "type": "string",
                    "description": "Paper abstract text.",
                },
                "authors": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of author names.",
                },
                "url": {
                    "type": "string",
                    "description": "Canonical paper URL.",
                },
                "published": {
                    "type": "string",
                    "description": "Publication date string.",
                },
                "categories": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Subject categories.",
                },
                "save_to_library": {
                    "type": "boolean",
                    "description": "Persist the paper and structured analysis in SQLite storage (default true).",
                },
            },
            "required": ["research_goal"],
        },
        handler=analyze_paper,
    )

    return registry
