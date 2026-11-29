"""Unit tests for the arXiv discovery client."""

from __future__ import annotations

import httpx
import pytest

from scholarloop.discovery.arxiv import (
    _extract_arxiv_id,
    parse_arxiv_feed,
    search_arxiv,
)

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


def test_parse_arxiv_feed_handles_empty_feed() -> None:
    empty_xml = '<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>'

    assert parse_arxiv_feed("") == []
    assert parse_arxiv_feed("   ") == []
    assert parse_arxiv_feed(empty_xml) == []


def test_search_arxiv_handles_empty_results() -> None:
    empty_xml = '<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>'

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=empty_xml)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        papers = search_arxiv("unknown topic", client=client)

    assert papers == []


def test_search_arxiv_raises_http_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        with pytest.raises(httpx.HTTPStatusError):
            search_arxiv("agentic research", client=client)


def test_parse_arxiv_feed_rejects_malformed_xml() -> None:
    with pytest.raises(ValueError, match="Invalid XML"):
        parse_arxiv_feed("<feed><entry><title>Broken</feed>")


def test_parse_arxiv_feed_skips_entries_missing_required_fields() -> None:
    xml_text = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title>Missing ID</title>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2501.00001v1</id>
    <title>   </title>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2501.00002v1</id>
    <title>Valid Paper</title>
  </entry>
</feed>
"""
    papers = parse_arxiv_feed(xml_text)

    assert len(papers) == 1
    assert papers[0].id == "arxiv:2501.00002v1"
    assert papers[0].title == "Valid Paper"


def test_search_arxiv_removes_duplicate_papers_preserving_order() -> None:
    xml_text = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2501.00001v1</id>
    <title>First Paper</title>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2501.00001v1</id>
    <title>Duplicate First Paper</title>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2501.00002v1</id>
    <title>Second Paper</title>
  </entry>
</feed>
"""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=xml_text)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        papers = search_arxiv("agentic research", client=client)

    assert [paper.id for paper in papers] == [
        "arxiv:2501.00001v1",
        "arxiv:2501.00002v1",
    ]
    assert papers[0].title == "First Paper"


def test_search_arxiv_caps_max_results_at_20() -> None:
    captured_params: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(200, text=SAMPLE_ARXIV_ATOM)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        papers = search_arxiv("agentic research", max_results=50, client=client)

    assert captured_params["max_results"] == "20"
    assert len(papers) == 1


def test_extract_arxiv_id_supports_old_and_new_styles_and_rejects_empty_path() -> None:
    assert _extract_arxiv_id("http://arxiv.org/abs/2501.01234v1") == "arxiv:2501.01234v1"
    assert _extract_arxiv_id("http://arxiv.org/abs/hep-th/9901001v1") == "arxiv:hep-th/9901001v1"

    for invalid_id in ("http://arxiv.org/", "https://arxiv.org/abs/", "http://arxiv.org"):
        with pytest.raises(ValueError, match="identifier"):
            _extract_arxiv_id(invalid_id)


def test_parse_arxiv_feed_skips_entries_with_empty_id_path() -> None:
    xml_text = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/</id>
    <title>Malformed Empty Path ID</title>
  </entry>
  <entry>
    <id>https://arxiv.org/abs/</id>
    <title>Malformed Empty Abs Path</title>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/hep-th/9901001v1</id>
    <title>Valid Old Style Paper</title>
  </entry>
</feed>
"""
    papers = parse_arxiv_feed(xml_text)

    assert len(papers) == 1
    assert papers[0].id == "arxiv:hep-th/9901001v1"


def test_search_arxiv_preserves_prefixed_query() -> None:
    captured_params: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(200, text=SAMPLE_ARXIV_ATOM)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        papers = search_arxiv("cat:cs.AI retrieval", client=client)

    assert captured_params["search_query"] == "cat:cs.AI retrieval"
    assert len(papers) == 1


def test_search_arxiv_clamps_max_results_lower_bound() -> None:
    captured_params: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(200, text=SAMPLE_ARXIV_ATOM)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        papers = search_arxiv("agentic research", max_results=0, client=client)

    assert captured_params["max_results"] == "1"
    assert len(papers) == 1


def test_search_arxiv_rejects_malformed_xml() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<feed><entry><title>Broken</feed>")

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        with pytest.raises(ValueError, match="Invalid XML"):
            search_arxiv("agentic research", client=client)


def test_search_arxiv_raises_timeout_and_request_errors() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with httpx.Client(transport=httpx.MockTransport(timeout_handler)) as client:
        with pytest.raises(httpx.TimeoutException):
            search_arxiv("agentic research", client=client)

    def request_error_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection failed", request=request)

    with httpx.Client(transport=httpx.MockTransport(request_error_handler)) as client:
        with pytest.raises(httpx.RequestError):
            search_arxiv("agentic research", client=client)
