# ScholarLoop

Autonomous AI research agent for discovering, analysing, organising and monitoring academic research.

## Overview

ScholarLoop is a Python-based research assistant designed to help users discover academic works, analyse research papers, and organise research materials.

## Research Discovery

ScholarLoop currently supports two discovery sources:

- **arXiv** - Searches academic papers using the arXiv API.
- **OpenAlex** - Searches scholarly works using the OpenAlex API.

Both discovery clients normalize their results into a shared `Paper` data model, deduplicate papers by canonical `id` while preserving order, and clamp `max_results` to the `1` to `20` range consistent with the agent tool schemas.

### Malformed Data & Error Handling

- **arXiv (`src/scholarloop/discovery/arxiv.py`)**: Rejects empty queries and malformed XML feeds (`ValueError`), skips entries missing valid identifiers or titles, and propagates `httpx.HTTPStatusError` and `httpx.RequestError` (including timeouts).
- **OpenAlex (`src/scholarloop/discovery/openalex.py`)**: Rejects empty queries, invalid JSON responses, non-dictionary payloads, and non-list `results` fields (`ValueError`); skips malformed individual records (`ValueError`, `TypeError`, `AttributeError`); ignores malformed optional fields (`authors`, `publication_date`, `pdf_url`, `topics`, `abstract_inverted_index`, `doi`) rather than discarding valid papers; and propagates `httpx.HTTPStatusError` and `httpx.RequestError` (including timeouts).

### Retrieved Metadata

Depending on availability from the source, the discovery modules retrieve:

- Paper or work ID
- Title
- Authors
- Abstract
- Publication date
- Landing page URL
- PDF URL
- Categories or topics
- DOI

OpenAlex abstracts are reconstructed from its inverted-index representation when available.

## Agent Integration

The default agent tool registry exposes:

- `search_arxiv_papers`
- `search_openalex_papers`
- `analyze_paper`

The discovery tools return normalized paper metadata to the agent. External metadata is treated as untrusted input.

## Technology Stack

- Python
- HTTPX
- Pydantic
- Google Gemini API
- SQLite
- Pytest

## Project Structure

```text
src/
    scholarloop/
        agent/
        analysis/
        discovery/
            arxiv.py
            openalex.py
        monitor/
        storage/
        schemas.py
        config.py

tests/
```

## Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

## Running Tests

Run the complete test suite:

```powershell
python -m pytest -v
```

## Discovery Module Tests

The discovery modules include tests for:

- Metadata parsing and normalization (including optional field fallbacks)
- Abstract reconstruction and malformed inverted-index handling
- Query validation and result limit clamping (`1` to `20`)
- Duplicate removal
- Empty search results
- Malformed XML, invalid JSON, and malformed record handling
- HTTP status, timeout, and request error handling
- Agent tool registration, execution, and error reporting

## Current Status

The arXiv and OpenAlex discovery clients are implemented and integrated into the default agent tool registry. Automated tests cover discovery behavior and tool integration.
