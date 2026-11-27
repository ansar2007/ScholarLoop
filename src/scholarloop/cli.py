"""Minimal CLI entrypoint for ScholarLoop MVP v0.1."""

from __future__ import annotations

import argparse
import sys

from scholarloop.agent.loop import ScholarLoopAgent
from scholarloop.config import load_settings
from scholarloop.discovery.arxiv import search_arxiv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scholarloop",
        description="ScholarLoop — Autonomous AI academic research assistant (MVP v0.1)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    search_cmd = subparsers.add_parser("search", help="Search arXiv papers directly")
    search_cmd.add_argument("query", help="Search topic or arXiv query string")
    search_cmd.add_argument("--max-results", type=int, default=5, help="Max results (1-50)")

    ask_cmd = subparsers.add_parser("ask", help="Run the Gemini-powered ScholarLoop agent")
    ask_cmd.add_argument("goal", help="Research question or discovery goal")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = load_settings()

    try:
        if args.command == "search":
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

        if args.command == "ask":
            agent = ScholarLoopAgent(settings=settings)
            result = agent.run(args.goal)
            print(result.answer)
            if result.papers_found:
                print(f"\nDiscovered {len(result.papers_found)} paper(s):")
                for paper in result.papers_found:
                    print(f"- [{paper.id}] {paper.title} ({paper.url})")
            return 0
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
