"""Modular tool registry for the ScholarLoop agent."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from scholarloop.analysis.analyzer import GeminiPaperAnalyzer
from scholarloop.config import Settings
from scholarloop.discovery.arxiv import search_arxiv
from scholarloop.discovery.openalex import search_openalex
from scholarloop.monitor.store import SQLiteWatchStore
from scholarloop.monitor.watcher import ResearchMonitor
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
    monitor: ResearchMonitor | None = None,
) -> ToolRegistry:
    """Create the default MVP tool registry."""
    registry = ToolRegistry()
    active_analyzer = analyzer or GeminiPaperAnalyzer(settings)

    def _get_store() -> LibraryStore:
        return store if store is not None else SQLiteLibraryStore(settings.db_path)

    def _get_monitor() -> ResearchMonitor:
        if monitor is not None:
            return monitor
        return ResearchMonitor(
            watch_store=SQLiteWatchStore(settings.db_path),
            timeout=settings.request_timeout,
        )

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

    def save_paper_to_library(
        paper_id: str,
        title: str = "",
        abstract: str = "",
        authors: list[str] | None = None,
        url: str = "",
        published: str | None = None,
        categories: list[str] | None = None,
        doi: str | None = None,
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        entry = _get_store().save_paper(
            {
                "id": paper_id,
                "title": title,
                "abstract": abstract,
                "authors": authors or [],
                "url": url,
                "published": published,
                "categories": categories or [],
                "doi": doi,
            },
            tags=tags,
        )
        return {"entry": entry.model_dump()}

    def list_library_papers(tag: str | None = None, limit: int = 20) -> dict[str, Any]:
        clamped_limit = max(1, min(limit, 100))
        entries = _get_store().list_papers(tag=tag, limit=clamped_limit)
        return {
            "count": len(entries),
            "entries": [entry.model_dump() for entry in entries],
        }

    def get_library_paper(paper_id: str) -> dict[str, Any]:
        entry = _get_store().get_paper(paper_id)
        if entry is None:
            raise ValueError(f"Paper '{paper_id}' was not found in the library.")
        return {"entry": entry.model_dump()}

    def update_library_paper(
        paper_id: str,
        title: str | None = None,
        authors: list[str] | None = None,
        abstract: str | None = None,
        published: str | None = None,
        url: str | None = None,
        pdf_url: str | None = None,
        categories: list[str] | None = None,
        doi: str | None = None,
        tags: list[str] | None = None,
        add_tags: list[str] | None = None,
        remove_tags: list[str] | None = None,
    ) -> dict[str, Any]:
        entry = _get_store().update_paper(
            paper_id,
            title=title,
            authors=authors,
            abstract=abstract,
            published=published,
            url=url,
            pdf_url=pdf_url,
            categories=categories,
            doi=doi,
            tags=tags,
            add_tags=add_tags,
            remove_tags=remove_tags,
        )
        if entry is None:
            raise ValueError(f"Paper '{paper_id}' was not found in the library.")
        return {"entry": entry.model_dump()}

    def remove_library_paper(paper_id: str) -> dict[str, Any]:
        removed = _get_store().delete_paper(paper_id)
        return {"paper_id": paper_id, "removed": removed}

    def list_library_tags() -> dict[str, Any]:
        tags = _get_store().list_tags()
        return {"count": len(tags), "tags": tags}

    def add_watch_topic(
        topic: str,
        query: str | None = None,
        topic_id: str | None = None,
    ) -> dict[str, Any]:
        saved_topic = _get_monitor().add_topic(topic=topic, query=query, topic_id=topic_id)
        return {"watch_topic": saved_topic.model_dump()}

    def list_watch_topics() -> dict[str, Any]:
        topics = _get_monitor().list_topics()
        return {
            "count": len(topics),
            "topics": [t.model_dump() for t in topics],
        }

    def remove_watch_topic(topic_id: str) -> dict[str, Any]:
        removed = _get_monitor().remove_topic(topic_id)
        return {"topic_id": topic_id, "removed": removed}

    def sync_watch_topics_from_library(limit: int = 10) -> dict[str, Any]:
        synced = _get_monitor().sync_topics_from_library(_get_store(), limit=limit)
        return {
            "count": len(synced),
            "topics": [t.model_dump() for t in synced],
        }

    def check_watch_topics(
        topic_id: str | None = None,
        max_results: int = 5,
        save_new_papers: bool = False,
    ) -> dict[str, Any]:
        active_monitor = _get_monitor()
        results = (
            [active_monitor.check_topic(topic_id, max_results=max_results)]
            if topic_id
            else active_monitor.check_all_topics(max_results=max_results)
        )

        if save_new_papers:
            active_store = _get_store()
            for res in results:
                for paper in res.new_papers:
                    active_store.save_paper(paper, tags=[res.topic.topic])

        return {
            "source_trust": "untrusted_external_metadata",
            "topics_checked": len(results),
            "total_new_papers": sum(len(res.new_papers) for res in results),
            "results": [res.model_dump() for res in results],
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

    registry.register(
        name="save_paper_to_library",
        description="Save or update a discovered paper and optional tags in the local SQLite library.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "paper_id": {"type": "string", "description": "arXiv ID or canonical paper ID."},
                "title": {"type": "string", "description": "Paper title."},
                "abstract": {"type": "string", "description": "Paper abstract."},
                "authors": {"type": "array", "items": {"type": "string"}},
                "url": {"type": "string", "description": "Paper URL."},
                "published": {"type": "string"},
                "categories": {"type": "array", "items": {"type": "string"}},
                "doi": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["paper_id"],
        },
        handler=save_paper_to_library,
    )

    registry.register(
        name="list_library_papers",
        description="List papers saved in the local SQLite library, optionally filtered by tag.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "tag": {"type": "string", "description": "Optional case-insensitive tag filter."},
                "limit": {"type": "integer", "description": "Maximum number of entries to return."},
            },
        },
        handler=list_library_papers,
    )

    registry.register(
        name="get_library_paper",
        description="Retrieve a specific paper and its saved analysis from the local library by paper_id.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "paper_id": {"type": "string", "description": "Canonical or versioned arXiv ID."},
            },
            "required": ["paper_id"],
        },
        handler=get_library_paper,
    )

    registry.register(
        name="update_library_paper",
        description=(
            "Update metadata fields (title, authors, abstract, published, url, pdf_url, categories, doi) "
            "and/or manage tags (tags, add_tags, remove_tags) for an existing saved paper while preserving analysis."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "paper_id": {"type": "string", "description": "Canonical or versioned arXiv ID."},
                "title": {"type": "string"},
                "authors": {"type": "array", "items": {"type": "string"}},
                "abstract": {"type": "string"},
                "published": {"type": "string"},
                "url": {"type": "string"},
                "pdf_url": {"type": "string"},
                "categories": {"type": "array", "items": {"type": "string"}},
                "doi": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "add_tags": {"type": "array", "items": {"type": "string"}},
                "remove_tags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["paper_id"],
        },
        handler=update_library_paper,
    )

    registry.register(
        name="remove_library_paper",
        description="Remove a saved paper from the local SQLite library by paper_id.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "paper_id": {"type": "string", "description": "Canonical or versioned arXiv ID."},
            },
            "required": ["paper_id"],
        },
        handler=remove_library_paper,
    )

    registry.register(
        name="list_library_tags",
        description="List all distinct tags currently assigned to papers in the local library.",
        parameters_json_schema={"type": "object", "properties": {}},
        handler=list_library_tags,
    )

    registry.register(
        name="add_watch_topic",
        description="Register a research topic or query to monitor for newly discovered arXiv papers.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "Human-readable research interest or topic."},
                "query": {"type": "string", "description": "Optional arXiv search query (defaults to topic)."},
                "topic_id": {"type": "string", "description": "Optional explicit topic ID."},
            },
            "required": ["topic"],
        },
        handler=add_watch_topic,
    )

    registry.register(
        name="list_watch_topics",
        description="List all currently monitored research topics and their seen-paper counts.",
        parameters_json_schema={"type": "object", "properties": {}},
        handler=list_watch_topics,
    )

    registry.register(
        name="remove_watch_topic",
        description="Remove a monitored research topic by topic_id.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "topic_id": {"type": "string", "description": "ID of the watch topic to remove."},
            },
            "required": ["topic_id"],
        },
        handler=remove_watch_topic,
    )

    registry.register(
        name="sync_watch_topics_from_library",
        description="Create monitored watch topics from tags on papers already saved in the library.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Maximum number of tag-based topics to sync."},
            },
        },
        handler=sync_watch_topics_from_library,
    )

    registry.register(
        name="check_watch_topics",
        description=(
            "Check one or all monitored research topics on arXiv and return only unseen papers "
            "(preventing duplicate paper notifications)."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "topic_id": {"type": "string", "description": "Optional single watch topic ID to check."},
                "max_results": {"type": "integer", "description": "Max papers fetched per topic (1-50)."},
                "save_new_papers": {
                    "type": "boolean",
                    "description": "Also save newly discovered papers to the local library (default false).",
                },
            },
        },
        handler=check_watch_topics,
    )

    return registry
