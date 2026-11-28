"""CLI entrypoint for ScholarLoop MVP v0.1.

Commands
--------
search   -- search arXiv directly (no LLM)
ask      -- run the full Gemini-powered agent loop
library  -- manage the local SQLite paper library
watch    -- manage and check monitored research topics
"""

from __future__ import annotations

import argparse
import json
import sys

from scholarloop.agent.loop import ScholarLoopAgent
from scholarloop.config import Settings, load_settings
from scholarloop.discovery.arxiv import search_arxiv
from scholarloop.monitor.store import SQLiteWatchStore
from scholarloop.monitor.watcher import ResearchMonitor
from scholarloop.storage.sqlite import SQLiteLibraryStore


# ---------------------------------------------------------------------------
# Parser construction
# ---------------------------------------------------------------------------

def _add_library_subparser(subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    lib_parser = subparsers.add_parser("library", help="Manage the local paper library")
    lib_subs = lib_parser.add_subparsers(dest="library_cmd", required=True)

    # library list
    lp_list = lib_subs.add_parser("list", help="List saved papers")
    lp_list.add_argument("--tag", default=None, help="Filter by tag")
    lp_list.add_argument("--limit", type=int, default=20, help="Max results")

    # library get
    lp_get = lib_subs.add_parser("get", help="Retrieve one saved paper")
    lp_get.add_argument("paper_id", help="Canonical paper ID (e.g. arxiv:2501.01234)")

    # library save
    lp_save = lib_subs.add_parser("save", help="Save a paper by ID and optional metadata")
    lp_save.add_argument("paper_id", help="Canonical or versioned arXiv ID")
    lp_save.add_argument("--title", default="", help="Paper title")
    lp_save.add_argument("--abstract", default="", help="Abstract text")
    lp_save.add_argument("--url", default="", help="Paper URL")
    lp_save.add_argument("--tags", nargs="*", default=None, help="Tags to assign")

    # library update
    lp_update = lib_subs.add_parser("update", help="Update paper metadata or tags")
    lp_update.add_argument("paper_id", help="Canonical or versioned arXiv ID")
    lp_update.add_argument("--title", default=None)
    lp_update.add_argument("--abstract", default=None)
    lp_update.add_argument("--url", default=None)
    lp_update.add_argument("--add-tags", nargs="*", dest="add_tags", default=None)
    lp_update.add_argument("--remove-tags", nargs="*", dest="remove_tags", default=None)
    lp_update.add_argument("--tags", nargs="*", default=None, help="Replace all tags")

    # library remove
    lp_rm = lib_subs.add_parser("remove", help="Remove a paper from the library")
    lp_rm.add_argument("paper_id", help="Canonical or versioned arXiv ID")

    # library tags
    lib_subs.add_parser("tags", help="List all distinct tags in the library")


def _add_watch_subparser(subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    watch_parser = subparsers.add_parser("watch", help="Manage monitored research topics")
    watch_subs = watch_parser.add_subparsers(dest="watch_cmd", required=True)

    # watch add
    wa_add = watch_subs.add_parser("add", help="Add a research topic to monitor")
    wa_add.add_argument("topic", help="Human-readable research topic")
    wa_add.add_argument("--query", default=None, help="Optional arXiv search query")
    wa_add.add_argument("--id", dest="topic_id", default=None, help="Optional explicit topic ID")

    # watch list
    watch_subs.add_parser("list", help="List all monitored topics")

    # watch check
    wa_check = watch_subs.add_parser("check", help="Check topic(s) for new papers")
    wa_check.add_argument("topic_id", nargs="?", default=None, help="Check one topic (omit for all)")
    wa_check.add_argument("--max-results", type=int, default=5, dest="max_results")
    wa_check.add_argument(
        "--save",
        action="store_true",
        help="Persist newly discovered papers to the library",
    )

    # watch remove
    wa_rm = watch_subs.add_parser("remove", help="Remove a monitored topic")
    wa_rm.add_argument("topic_id", help="Topic ID to remove")

    # watch sync
    wa_sync = watch_subs.add_parser("sync", help="Sync topics from library tags")
    wa_sync.add_argument("--limit", type=int, default=10, help="Max topics to sync")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scholarloop",
        description="ScholarLoop — Autonomous AI academic research assistant (MVP v0.1)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- search ---
    search_cmd = subparsers.add_parser("search", help="Search arXiv papers directly")
    search_cmd.add_argument("query", help="Search topic or arXiv query string")
    search_cmd.add_argument("--max-results", type=int, default=5, help="Max results (1-50)")

    # --- ask ---
    ask_cmd = subparsers.add_parser("ask", help="Run the Gemini-powered ScholarLoop agent")
    ask_cmd.add_argument("goal", help="Research question or discovery goal")

    # --- library ---
    _add_library_subparser(subparsers)

    # --- watch ---
    _add_watch_subparser(subparsers)

    return parser


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

def _handle_search(args: argparse.Namespace, settings: Settings) -> int:
    papers = search_arxiv(
        query=args.query,
        max_results=args.max_results,
        timeout=settings.request_timeout,
    )
    if not papers:
        print("No papers found.")
        return 0
    for idx, paper in enumerate(papers, start=1):
        authors = ", ".join(paper.authors[:3]) + (" et al." if len(paper.authors) > 3 else "")
        print(f"{idx}. [{paper.id}] {paper.title}")
        if authors:
            print(f"   Authors: {authors}")
        print(f"   URL: {paper.url}")
    return 0


def _handle_ask(args: argparse.Namespace, settings: Settings) -> int:
    agent = ScholarLoopAgent(settings=settings)
    result = agent.run(args.goal)
    print(result.answer)
    if result.papers_found:
        print(f"\nDiscovered {len(result.papers_found)} paper(s):")
        for paper in result.papers_found:
            print(f"- [{paper.id}] {paper.title} ({paper.url})")
    return 0


def _handle_library(args: argparse.Namespace, settings: Settings) -> int:
    store = SQLiteLibraryStore(settings.db_path)
    cmd = args.library_cmd

    if cmd == "list":
        entries = store.list_papers(tag=args.tag, limit=args.limit)
        if not entries:
            print("Library is empty.")
            return 0
        print(f"{'ID':<36}  {'Title':<55}  Tags")
        print("-" * 100)
        for entry in entries:
            tags_str = ", ".join(entry.tags) if entry.tags else "—"
            title_short = (entry.paper.title[:52] + "…") if len(entry.paper.title) > 55 else entry.paper.title
            print(f"{entry.paper.id:<36}  {title_short:<55}  {tags_str}")
        return 0

    if cmd == "get":
        entry = store.get_paper(args.paper_id)
        if entry is None:
            print(f"Paper '{args.paper_id}' not found in library.", file=sys.stderr)
            return 1
        print(json.dumps(entry.model_dump(), indent=2, default=str))
        return 0

    if cmd == "save":
        entry = store.save_paper(
            {
                "id": args.paper_id,
                "title": args.title,
                "abstract": args.abstract,
                "authors": [],
                "url": args.url,
            },
            tags=args.tags,
        )
        print(f"Saved: [{entry.paper.id}] {entry.paper.title or '(no title)'}")
        return 0

    if cmd == "update":
        entry = store.update_paper(
            args.paper_id,
            title=args.title,
            abstract=args.abstract,
            url=args.url,
            tags=args.tags,
            add_tags=args.add_tags,
            remove_tags=args.remove_tags,
        )
        if entry is None:
            print(f"Paper '{args.paper_id}' not found in library.", file=sys.stderr)
            return 1
        tags_str = ", ".join(entry.tags) if entry.tags else "—"
        print(f"Updated: [{entry.paper.id}] Tags: {tags_str}")
        return 0

    if cmd == "remove":
        removed = store.delete_paper(args.paper_id)
        if removed:
            print(f"Removed '{args.paper_id}' from library.")
        else:
            print(f"Paper '{args.paper_id}' was not found.", file=sys.stderr)
            return 1
        return 0

    if cmd == "tags":
        tags = store.list_tags()
        if not tags:
            print("No tags found.")
            return 0
        for tag in tags:
            print(f"  {tag}")
        return 0

    return 0


def _handle_watch(args: argparse.Namespace, settings: Settings) -> int:
    watch_store = SQLiteWatchStore(settings.db_path)
    lib_store = SQLiteLibraryStore(settings.db_path)
    monitor = ResearchMonitor(watch_store=watch_store, timeout=settings.request_timeout)
    cmd = args.watch_cmd

    if cmd == "add":
        topic = monitor.add_topic(topic=args.topic, query=args.query, topic_id=args.topic_id)
        print(f"Watching: [{topic.id}] {topic.topic!r}  (query: {topic.query!r})")
        return 0

    if cmd == "list":
        topics = monitor.list_topics()
        if not topics:
            print("No monitored topics.")
            return 0
        print(f"{'ID':<36}  {'Topic':<35}  Seen  Last checked")
        print("-" * 100)
        for t in topics:
            seen_count = len(t.seen_paper_ids)
            last = t.last_checked or "never"
            print(f"{t.id:<36}  {t.topic:<35}  {seen_count:<5}  {last}")
        return 0

    if cmd == "check":
        if args.topic_id:
            results = [monitor.check_topic(args.topic_id, max_results=args.max_results)]
        else:
            results = monitor.check_all_topics(max_results=args.max_results)

        if args.save:
            for res in results:
                for paper in res.new_papers:
                    lib_store.save_paper(paper, tags=[res.topic.topic])

        for res in results:
            status = f"error: {res.error}" if res.error else f"{len(res.new_papers)} new paper(s)"
            print(f"[{res.topic.id}] {res.topic.topic!r}: {status}")
            for paper in res.new_papers:
                print(f"  • [{paper.id}] {paper.title}")
                print(f"    {paper.url}")
        return 0

    if cmd == "remove":
        removed = monitor.remove_topic(args.topic_id)
        if removed:
            print(f"Removed topic '{args.topic_id}'.")
        else:
            print(f"Topic '{args.topic_id}' was not found.", file=sys.stderr)
            return 1
        return 0

    if cmd == "sync":
        synced = monitor.sync_topics_from_library(lib_store, limit=args.limit)
        if not synced:
            print("No new topics synced (no tags found in library).")
            return 0
        for t in synced:
            print(f"  Synced: [{t.id}] {t.topic!r}")
        return 0

    return 0


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = load_settings()

    try:
        if args.command == "search":
            return _handle_search(args, settings)
        if args.command == "ask":
            return _handle_ask(args, settings)
        if args.command == "library":
            return _handle_library(args, settings)
        if args.command == "watch":
            return _handle_watch(args, settings)
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
