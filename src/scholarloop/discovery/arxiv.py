"""arXiv Atom API client for ScholarLoop discovery."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

import httpx

from scholarloop.schemas import Paper

ARXIV_API_URL = "https://export.arxiv.org/api/query"
_ATOM_NS = "http://www.w3.org/2005/Atom"
_ARXIV_NS = "http://arxiv.org/schemas/atom"
_NS = {"atom": _ATOM_NS, "arxiv": _ARXIV_NS}
_PREFIX_PATTERN = re.compile(r"\b(?:ti|au|abs|co|jr|cat|rn|id|all):")


def _normalize_whitespace(text: str | None) -> str:
    if not text:
        return ""
    return " ".join(text.split())


def _extract_arxiv_id(raw_id_url: str) -> str:
    cleaned = raw_id_url.strip()
    if not cleaned:
        raise ValueError("arXiv entry is missing a valid identifier.")

    parsed = urlparse(cleaned)
    path = parsed.path.strip("/")
    if path.startswith("abs/"):
        path = path[len("abs/") :].strip("/")
    elif path == "abs":
        path = ""

    if not path:
        raise ValueError("arXiv entry is missing a valid identifier.")

    return f"arxiv:{path}"


def _build_search_query(query: str) -> str:
    cleaned = query.strip()
    if not cleaned:
        raise ValueError("Search query must not be empty.")
    if _PREFIX_PATTERN.search(cleaned):
        return cleaned
    return f"all:{cleaned}"


def parse_arxiv_feed(xml_text: str) -> list[Paper]:
    """Parse an arXiv Atom XML response into normalized `Paper` objects."""
    if not xml_text.strip():
        return []

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError("Invalid XML response from arXiv API.") from exc

    papers: list[Paper] = []
    seen_ids: set[str] = set()

    for entry in root.findall("atom:entry", _NS):
        raw_id = _normalize_whitespace(entry.findtext("atom:id", default="", namespaces=_NS))
        title = _normalize_whitespace(entry.findtext("atom:title", default="", namespaces=_NS))
        if not raw_id or not title:
            continue

        try:
            paper_id = _extract_arxiv_id(raw_id)
        except ValueError:
            continue

        if paper_id in seen_ids:
            continue
        seen_ids.add(paper_id)

        abstract = _normalize_whitespace(entry.findtext("atom:summary", default="", namespaces=_NS))
        published = _normalize_whitespace(entry.findtext("atom:published", default="", namespaces=_NS)) or None

        authors = [
            _normalize_whitespace(author_el.findtext("atom:name", default="", namespaces=_NS))
            for author_el in entry.findall("atom:author", _NS)
        ]
        authors = [name for name in authors if name]

        abs_url = raw_id
        pdf_url: str | None = None
        for link_el in entry.findall("atom:link", _NS):
            href = (link_el.attrib.get("href") or "").strip()
            if not href:
                continue
            rel = link_el.attrib.get("rel", "")
            link_title = link_el.attrib.get("title", "")
            if rel == "alternate":
                abs_url = href
            elif link_title == "pdf":
                pdf_url = href

        if pdf_url is None and "/abs/" in abs_url:
            pdf_url = abs_url.replace("/abs/", "/pdf/", 1)

        categories = [
            term.strip()
            for cat_el in entry.findall("atom:category", _NS)
            if (term := cat_el.attrib.get("term", "").strip())
        ]

        doi = _normalize_whitespace(entry.findtext("arxiv:doi", default="", namespaces=_NS)) or None

        papers.append(
            Paper(
                id=paper_id,
                source="arxiv",
                title=title,
                authors=authors,
                abstract=abstract,
                published=published,
                url=abs_url,
                pdf_url=pdf_url,
                categories=categories,
                doi=doi,
            )
        )

    return papers


def search_arxiv(
    query: str,
    max_results: int = 5,
    timeout: float = 15.0,
    client: httpx.Client | None = None,
) -> list[Paper]:
    """Query the arXiv Atom API and return normalized `Paper` records.

    Raises:
        ValueError: If `query` is empty or arXiv returns malformed XML.
        httpx.HTTPStatusError: If arXiv returns a non-success HTTP status code.
        httpx.RequestError: If the HTTP request fails or times out.
    """
    search_query = _build_search_query(query)
    clamped_results = max(1, min(max_results, 20))
    params = {
        "search_query": search_query,
        "start": 0,
        "max_results": clamped_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }

    if client is not None:
        response = client.get(ARXIV_API_URL, params=params, timeout=timeout)
        response.raise_for_status()
        return parse_arxiv_feed(response.text)

    with httpx.Client(timeout=timeout, follow_redirects=True) as owned_client:
        response = owned_client.get(ARXIV_API_URL, params=params)
        response.raise_for_status()
        return parse_arxiv_feed(response.text)
