
"""Unit tests for the OpenAlex discovery client."""

from __future__ import annotations

import httpx
import pytest

from scholarloop.discovery.openalex import (
    _reconstruct_abstract,
    parse_openalex_work,
    search_openalex,
)


SAMPLE_OPENALEX_WORK = {
    "id": "https://openalex.org/W4232533539",
    "doi": "https://doi.org/10.1000/test.doi",
    "title": "Machine Learning Research",
    "publication_date": "2025-01-15",
    "authorships": [
        {"author": {"display_name": "Grace Hopper"}},
        {"author": {"display_name": "Alan Turing"}},
    ],
    "abstract_inverted_index": {
        "Machine": [0],
        "learning": [1],
        "improves": [2],
        "research.": [3],
    },
    "primary_location": {
        "landing_page_url": "https://example.com/paper",
        "pdf_url": "https://example.com/paper.pdf",
    },
    "best_oa_location": {
        "pdf_url": "https://example.com/open-access.pdf",
    },
    "topics": [
        {"display_name": "Machine Learning"},
        {"display_name": "Artificial Intelligence"},
    ],
}


def test_reconstruct_abstract() -> None:
    inverted_index = {
        "Learning": [2],
        "Machine": [0],
        "is": [1],
    }

    assert _reconstruct_abstract(inverted_index) == "Machine is Learning"


def test_reconstruct_empty_abstract() -> None:
    assert _reconstruct_abstract(None) == ""
    assert _reconstruct_abstract({}) == ""


def test_parse_openalex_work_extracts_metadata() -> None:
    paper = parse_openalex_work(SAMPLE_OPENALEX_WORK)

    assert paper.id == "openalex:W4232533539"
    assert paper.source == "openalex"
    assert paper.title == "Machine Learning Research"
    assert paper.authors == ["Grace Hopper", "Alan Turing"]
    assert paper.abstract == "Machine learning improves research."
    assert paper.published == "2025-01-15"
    assert paper.url == "https://example.com/paper"
    assert paper.pdf_url == "https://example.com/open-access.pdf"
    assert paper.categories == [
        "Machine Learning",
        "Artificial Intelligence",
    ]
    assert paper.doi == "10.1000/test.doi"


def test_parse_openalex_work_without_abstract() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["abstract_inverted_index"] = None

    paper = parse_openalex_work(work)

    assert paper.abstract == ""


def test_parse_openalex_work_rejects_missing_id() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work.pop("id")

    with pytest.raises(ValueError):
        parse_openalex_work(work)


def test_parse_openalex_work_rejects_missing_title() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["title"] = ""

    with pytest.raises(ValueError):
        parse_openalex_work(work)


def test_search_openalex_uses_mock_transport() -> None:
    captured_params = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(
            200,
            json={"results": [SAMPLE_OPENALEX_WORK]},
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as client:
        papers = search_openalex(
            "  machine learning  ",
            max_results=3,
            client=client,
        )

    assert captured_params["search"] == "machine learning"
    assert captured_params["per-page"] == "3"
    assert len(papers) == 1
    assert papers[0].id == "openalex:W4232533539"


def test_search_openalex_removes_duplicate_papers() -> None:
    duplicate_work = SAMPLE_OPENALEX_WORK.copy()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"results": [SAMPLE_OPENALEX_WORK, duplicate_work]},
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as client:
        papers = search_openalex("machine learning", client=client)

    assert len(papers) == 1


def test_search_openalex_rejects_empty_query() -> None:
    with pytest.raises(ValueError):
        search_openalex("   ")


def test_search_openalex_handles_empty_results() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": []})

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as client:
        papers = search_openalex("unknown topic", client=client)

    assert papers == []


def test_search_openalex_raises_http_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as client:
        with pytest.raises(httpx.HTTPStatusError):
            search_openalex("machine learning", client=client)


def test_parse_openalex_work_handles_unexpected_location_types() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["primary_location"] = ["unexpected"]
    work["best_oa_location"] = "unexpected"

    paper = parse_openalex_work(work)

    assert paper.id == "openalex:W4232533539"
    assert paper.url == "https://doi.org/10.1000/test.doi"
    assert paper.pdf_url is None


def test_search_openalex_skips_malformed_records() -> None:
    malformed_missing_title = {"id": "https://openalex.org/W1"}
    malformed_bad_id_type = {"id": 123, "title": "Invalid ID Type"}
    malformed_bad_title_type = {
        "id": "https://openalex.org/W2",
        "title": 999,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "results": [
                    "not-a-dict",
                    malformed_missing_title,
                    malformed_bad_id_type,
                    malformed_bad_title_type,
                    SAMPLE_OPENALEX_WORK,
                ]
            },
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as client:
        papers = search_openalex("machine learning", client=client)

    assert len(papers) == 1
    assert papers[0].id == "openalex:W4232533539"


def test_search_openalex_caps_max_results_at_20() -> None:
    captured_params = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(
            200,
            json={"results": [SAMPLE_OPENALEX_WORK]},
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as client:
        papers = search_openalex(
            "machine learning",
            max_results=50,
            client=client,
        )

    assert captured_params["per-page"] == "20"
    assert len(papers) == 1


def test_parse_openalex_work_rejects_numeric_id() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["id"] = 12345

    with pytest.raises(ValueError):
        parse_openalex_work(work)


def test_parse_openalex_work_rejects_whitespace_id() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["id"] = "   "

    with pytest.raises(ValueError):
        parse_openalex_work(work)


def test_parse_openalex_work_uses_doi_url_fallback() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["primary_location"] = {}
    work["doi"] = "  http://doi.org/10.1000/test.doi  "

    paper = parse_openalex_work(work)

    assert paper.doi == "10.1000/test.doi"
    assert paper.url == "https://doi.org/10.1000/test.doi"


def test_parse_openalex_work_handles_malformed_doi() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["primary_location"] = {}
    work["doi"] = 12345

    paper = parse_openalex_work(work)

    assert paper.doi is None
    assert paper.url == "https://openalex.org/W4232533539"


def test_parse_openalex_work_handles_malformed_abstract_inverted_index() -> None:
    for bad_abstract in (
        "not-a-dict",
        ["not", "a", "dict"],
        {"Machine": "0"},
        {"Machine": ["invalid-pos"]},
        {"Machine": [True]},
        {123: [0]},
    ):
        work = SAMPLE_OPENALEX_WORK.copy()
        work["abstract_inverted_index"] = bad_abstract

        paper = parse_openalex_work(work)

        assert paper.id == "openalex:W4232533539"
        assert paper.abstract == ""


def test_search_openalex_keeps_paper_with_malformed_abstract() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["abstract_inverted_index"] = {"Machine": "bad-positions"}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": [work]})

    transport = httpx.MockTransport(handler)

    with httpx.Client(transport=transport) as client:
        papers = search_openalex("machine learning", client=client)

    assert len(papers) == 1
    assert papers[0].id == "openalex:W4232533539"
    assert papers[0].abstract == ""


def test_parse_openalex_work_handles_none_authorships() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["authorships"] = None

    paper = parse_openalex_work(work)

    assert paper.id == "openalex:W4232533539"
    assert paper.authors == []


def test_parse_openalex_work_rejects_non_string_title() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["title"] = 123

    with pytest.raises(ValueError, match="title"):
        parse_openalex_work(work)


def test_parse_openalex_work_ignores_non_string_author_display_name() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["authorships"] = [
        {"author": {"display_name": 123}},
        {"author": {"display_name": "   "}},
        {"author": {"display_name": "Grace Hopper"}},
    ]

    paper = parse_openalex_work(work)

    assert paper.authors == ["Grace Hopper"]


def test_parse_openalex_work_ignores_non_string_publication_date() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["publication_date"] = 20250115

    paper = parse_openalex_work(work)

    assert paper.id == "openalex:W4232533539"
    assert paper.published is None


def test_parse_openalex_work_ignores_non_string_pdf_url() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["best_oa_location"] = {"pdf_url": 123}
    work["primary_location"] = {
        "landing_page_url": "https://example.com/paper",
        "pdf_url": ["https://example.com/paper.pdf"],
    }

    paper = parse_openalex_work(work)

    assert paper.id == "openalex:W4232533539"
    assert paper.url == "https://example.com/paper"
    assert paper.pdf_url is None


def test_parse_openalex_work_ignores_non_string_topic_display_name() -> None:
    work = SAMPLE_OPENALEX_WORK.copy()
    work["topics"] = [
        {"display_name": 42},
        {"display_name": "   "},
        {"display_name": "Machine Learning"},
    ]

    paper = parse_openalex_work(work)

    assert paper.categories == ["Machine Learning"]


def test_parse_openalex_work_rejects_host_only_id() -> None:
    for invalid_id in ("https://openalex.org/", "https://openalex.org"):
        work = SAMPLE_OPENALEX_WORK.copy()
        work["id"] = invalid_id

        with pytest.raises(ValueError, match="ID"):
            parse_openalex_work(work)


def test_search_openalex_rejects_non_dict_json_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=["not", "a", "dict"])

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        with pytest.raises(ValueError, match="Invalid response"):
            search_openalex("machine learning", client=client)


def test_search_openalex_rejects_non_list_results() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": "not-a-list"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        with pytest.raises(ValueError, match="Invalid results"):
            search_openalex("machine learning", client=client)


def test_search_openalex_clamps_max_results_lower_bound() -> None:
    captured_params = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(200, json={"results": [SAMPLE_OPENALEX_WORK]})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        papers = search_openalex("machine learning", max_results=0, client=client)

    assert captured_params["per-page"] == "1"
    assert len(papers) == 1


def test_search_openalex_rejects_invalid_json_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>not json</html>")

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        with pytest.raises(ValueError, match="Invalid JSON"):
            search_openalex("machine learning", client=client)


def test_search_openalex_raises_timeout_and_request_errors() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with httpx.Client(transport=httpx.MockTransport(timeout_handler)) as client:
        with pytest.raises(httpx.TimeoutException):
            search_openalex("machine learning", client=client)

    def request_error_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection failed", request=request)

    with httpx.Client(transport=httpx.MockTransport(request_error_handler)) as client:
        with pytest.raises(httpx.RequestError):
            search_openalex("machine learning", client=client)
