"""OpenAlex API client for ScholarLoop discovery."""

from __future__ import annotations

from urllib.parse import urlparse

import httpx

from scholarloop.schemas import Paper


OPENALEX_API_URL = "https://api.openalex.org/works"



def _reconstruct_abstract(
    inverted_index: dict[str, list[int]] | None,
) -> str:
    """Reconstruct an abstract from OpenAlex's inverted index."""
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""

    words: dict[int, str] = {}

    for word, positions in inverted_index.items():
        if not isinstance(word, str) or not isinstance(positions, (list, tuple)):
            return ""
        for position in positions:
            if (
                not isinstance(position, int)
                or isinstance(position, bool)
                or position < 0
            ):
                return ""
            words[position] = word

    return " ".join(
        words[position] for position in sorted(words)
    )


def _clean_optional_str(value: object) -> str | None:
    """Return a stripped non-empty string, or None if missing or non-string."""
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def _normalize_doi(raw_doi: object) -> str | None:
    """Normalize a raw DOI value into a bare DOI string, or None if invalid."""
    if not isinstance(raw_doi, str):
        return None

    cleaned = raw_doi.strip()
    cleaned = (
        cleaned.removeprefix("https://doi.org/")
        .removeprefix("http://doi.org/")
        .strip()
    )
    return cleaned or None



def parse_openalex_work(work: dict) -> Paper:
    """Convert one OpenAlex work record into a normalized Paper object."""

    openalex_id = work.get("id", "")
    if not isinstance(openalex_id, str):
        raise ValueError("OpenAlex work is missing a valid ID.")

    cleaned_id = openalex_id.strip()
    if not cleaned_id:
        raise ValueError("OpenAlex work is missing a valid ID.")

    parsed_id = urlparse(cleaned_id)
    id_path = parsed_id.path.strip("/")
    if (parsed_id.scheme or parsed_id.netloc) and not id_path:
        raise ValueError("OpenAlex work is missing a valid ID.")

    paper_id = (id_path or cleaned_id).split("/")[-1].strip()

    if not paper_id:
        raise ValueError("OpenAlex work is missing a valid ID.")

    raw_title = work.get("title")
    if not isinstance(raw_title, str) or not raw_title.strip():
        raise ValueError("OpenAlex work is missing a valid title.")
    title = raw_title.strip()

    raw_authorships = work.get("authorships")
    if not isinstance(raw_authorships, list):
        raw_authorships = []

    authors = [
        name
        for authorship in raw_authorships
        if isinstance(authorship, dict)
        and isinstance(authorship.get("author"), dict)
        and (name := _clean_optional_str(authorship["author"].get("display_name"))) is not None
    ]

    abstract = _reconstruct_abstract(
        work.get("abstract_inverted_index")
    )

    published = _clean_optional_str(work.get("publication_date"))

    primary_location = work.get("primary_location")
    best_oa_location = work.get("best_oa_location")

    if not isinstance(primary_location, dict):
        primary_location = {}

    if not isinstance(best_oa_location, dict):
        best_oa_location = {}

    doi = _normalize_doi(work.get("doi"))

    landing_page_url = _clean_optional_str(primary_location.get("landing_page_url"))

    doi_url = f"https://doi.org/{doi}" if doi else None

    url = (
        landing_page_url
        or doi_url
        or cleaned_id
    )

    if not url:
        raise ValueError("OpenAlex work is missing a URL.")

    pdf_url = (
        _clean_optional_str(best_oa_location.get("pdf_url"))
        or _clean_optional_str(primary_location.get("pdf_url"))
    )

    raw_topics = work.get("topics")
    if not isinstance(raw_topics, list):
        raw_topics = []

    categories = [
        name
        for topic in raw_topics
        if isinstance(topic, dict)
        and (name := _clean_optional_str(topic.get("display_name"))) is not None
    ]

    return Paper(
        id=f"openalex:{paper_id}",
        source="openalex",
        title=title,
        authors=authors,
        abstract=abstract,
        published=published,
        url=url,
        pdf_url=pdf_url,
        categories=categories,
        doi=doi,
    )



def search_openalex(
    query: str,
    max_results: int = 5,
    timeout: float = 15.0,
    client: httpx.Client | None = None,
) -> list[Paper]:
    """Search OpenAlex for academic works and return normalized papers.

    Raises:
        ValueError: If `query` is empty or OpenAlex returns invalid JSON or payload structure.
        httpx.HTTPStatusError: If OpenAlex returns a non-success HTTP status code.
        httpx.RequestError: If the HTTP request fails or times out.
    """

    cleaned_query = " ".join(query.split())

    if not cleaned_query:
        raise ValueError("Search query cannot be empty.")

    max_results = max(1, min(max_results, 20))

    params = {
        "search": cleaned_query,
        "per-page": max_results,
    }

    if client is not None:
        response = client.get(
            OPENALEX_API_URL,
            params=params,
            timeout=timeout,
        )
        response.raise_for_status()
    else:
        with httpx.Client(timeout=timeout, follow_redirects=True) as owned_client:
            response = owned_client.get(
                OPENALEX_API_URL,
                params=params,
            )
            response.raise_for_status()

    try:
        payload = response.json()
    except ValueError as exc:
        raise ValueError("Invalid JSON response from OpenAlex API.") from exc

    if not isinstance(payload, dict):
        raise ValueError("Invalid response from OpenAlex API.")

    results = payload.get("results", [])

    if not isinstance(results, list):
        raise ValueError("Invalid results returned by OpenAlex API.")

    papers = []
    seen_ids = set()

    for work in results:
        if not isinstance(work, dict):
            continue

        try:
            paper = parse_openalex_work(work)
        except (ValueError, TypeError, AttributeError):
            continue

        if paper.id not in seen_ids:
            papers.append(paper)
            seen_ids.add(paper.id)

    return papers