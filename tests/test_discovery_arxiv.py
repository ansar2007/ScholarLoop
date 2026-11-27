"""Unit tests for the arXiv discovery client."""

from __future__ import annotations

import httpx
import pytest

from scholarloop.discovery.arxiv import parse_arxiv_feed, search_arxiv

SAMPLE_ARXIV_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2501.01234v1</id>
    <published>2025-01-03T12:00:00Z</published>
    <title>  Autonomous   Research\n  Agents  </title>
    <summary>
      We investigate modular   agent loops for academic literature discovery.
    </summary>
    <author><name>Grace Hopper</name></author>
    <author><name>Edsger Dijkstra</name></author>
    <arxiv:doi>10.1000/test.doi</arxiv:doi>
    <link rel="alternate" type="text/html" href="https://arxiv.org/abs/2501.01234v1"/>
    <link title="pdf" rel="related" type="application/pdf" href="https://arxiv.org/pdf/2501.01234v1"/>
    <category term="cs.AI" scheme="http://arxiv.org/schemas/atom"/>
    <category term="cs.IR" scheme="http://arxiv.org/schemas/atom"/>
  </entry>
</feed>
"""


def test_parse_arxiv_feed_extracts_normalized_paper() -> None:
    papers = parse_arxiv_feed(SAMPLE_ARXIV_ATOM)
    assert len(papers) == 1
    paper = papers[0]
    assert paper.id == "arxiv:2501.01234v1"
    assert paper.title == "Autonomous Research Agents"
    assert paper.abstract == "We investigate modular agent loops for academic literature discovery."
    assert paper.authors == ["Grace Hopper", "Edsger Dijkstra"]
    assert paper.published == "2025-01-03T12:00:00Z"
    assert paper.url == "https://arxiv.org/abs/2501.01234v1"
    assert paper.pdf_url == "https://arxiv.org/pdf/2501.01234v1"
    assert paper.categories == ["cs.AI", "cs.IR"]
    assert paper.doi == "10.1000/test.doi"


def test_search_arxiv_uses_mock_transport_and_builds_query() -> None:
    captured_params: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(200, text=SAMPLE_ARXIV_ATOM)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        papers = search_arxiv("agentic research", max_results=3, client=client)

    assert captured_params["search_query"] == "all:agentic research"
    assert captured_params["max_results"] == "3"
    assert len(papers) == 1
    assert papers[0].id == "arxiv:2501.01234v1"


def test_search_arxiv_rejects_empty_query() -> None:
    with pytest.raises(ValueError):
        search_arxiv("   ")
