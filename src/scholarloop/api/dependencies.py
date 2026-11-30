"""Centralized service initialization and FastAPI dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json

from fastapi import Depends
from pydantic import ValidationError

from scholarloop.agent.llm import GeminiClient
from scholarloop.agent.loop import ScholarLoopAgent
from scholarloop.agent.tools import ToolRegistry, build_default_registry
from scholarloop.analysis.analyzer import GeminiPaperAnalyzer, PaperAnalyzerProtocol
from scholarloop.config import Settings, load_settings
from scholarloop.monitor.store import SQLiteWatchStore, WatchStore
from scholarloop.monitor.watcher import ResearchMonitor
from scholarloop.storage.sqlite import SQLiteLibraryStore
from scholarloop.storage.store import LibraryStore


@dataclass(slots=True)
class ServiceContainer:
    """Shared singleton services wired once per application lifecycle."""

    settings: Settings
    llm: GeminiClient
    library_store: SQLiteLibraryStore
    watch_store: SQLiteWatchStore
    analyzer: GeminiPaperAnalyzer
    monitor: ResearchMonitor
    registry: ToolRegistry
    agent: ScholarLoopAgent


def build_service_container(settings: Settings | None = None) -> ServiceContainer:
    """Construct all shared ScholarLoop services from a single `Settings` instance."""
    resolved_settings = settings or load_settings()
    llm = GeminiClient(resolved_settings)
    library_store = SQLiteLibraryStore(resolved_settings.db_path)
    watch_store = SQLiteWatchStore(resolved_settings.db_path)
    analyzer = GeminiPaperAnalyzer(resolved_settings, llm=llm)
    monitor = ResearchMonitor(
        watch_store=watch_store,
        timeout=resolved_settings.request_timeout,
    )
    registry = build_default_registry(
        resolved_settings,
        analyzer=analyzer,
        store=library_store,
        monitor=monitor,
    )
    agent = ScholarLoopAgent(
        settings=resolved_settings,
        llm=llm,
        registry=registry,
    )
    return ServiceContainer(
        settings=resolved_settings,
        llm=llm,
        library_store=library_store,
        watch_store=watch_store,
        analyzer=analyzer,
        monitor=monitor,
        registry=registry,
        agent=agent,
    )


@lru_cache(maxsize=1)
def get_service_container() -> ServiceContainer:
    """Return the process-wide cached `ServiceContainer`."""
    return build_service_container()


def get_settings(
    container: ServiceContainer = Depends(get_service_container),
) -> Settings:
    """Provide application settings."""
    return container.settings


def get_library_store(
    container: ServiceContainer = Depends(get_service_container),
) -> LibraryStore:
    """Provide the shared library store."""
    return container.library_store


def get_watch_store(
    container: ServiceContainer = Depends(get_service_container),
) -> WatchStore:
    """Provide the shared watch store."""
    return container.watch_store


def get_monitor(
    container: ServiceContainer = Depends(get_service_container),
) -> ResearchMonitor:
    """Provide the shared research monitor."""
    return container.monitor


def get_analyzer(
    container: ServiceContainer = Depends(get_service_container),
) -> PaperAnalyzerProtocol:
    """Provide the shared paper analyzer."""
    return container.analyzer


def get_agent(
    container: ServiceContainer = Depends(get_service_container),
) -> ScholarLoopAgent:
    """Provide the shared ScholarLoop agent."""
    return container.agent


def is_missing_gemini_credentials(exc: BaseException) -> bool:
    """Return True if an exception chain indicates missing Gemini API credentials."""
    current: BaseException | None = exc
    visited: set[int] = set()
    while current is not None and id(current) not in visited:
        visited.add(id(current))
        if "GEMINI_API_KEY is not configured" in str(current):
            return True
        current = current.__cause__ or current.__context__
    return False


def is_structured_output_error(exc: BaseException) -> bool:
    """Return True when `PaperAnalysisError` reflects malformed/incomplete model output."""
    cause = exc.__cause__
    if cause is None:
        return True
    return isinstance(cause, (json.JSONDecodeError, ValidationError, ValueError, TypeError))


def extract_safe_error_info(exc: BaseException) -> tuple[str, int | None]:
    """Return `(exception_class_name, upstream_http_status_code)` safely.

    Never returns raw exception messages, API keys, or tracebacks.
    """
    target = exc.__cause__ or exc
    exc_class = type(target).__name__

    status_code: int | None = None
    current: BaseException | None = target
    visited: set[int] = set()
    while current is not None and id(current) not in visited:
        visited.add(id(current))
        code = getattr(current, "code", None)
        if isinstance(code, int):
            status_code = code
            break
        resp = getattr(current, "response", None)
        resp_status = getattr(resp, "status_code", None)
        if isinstance(resp_status, int):
            status_code = resp_status
            break
        current = current.__cause__ or current.__context__

    return exc_class, status_code
