# AI Research Analysis Module (`scholarloop.analysis`)

## 1. Module Overview

The AI Research Analysis module evaluates academic papers against a user's research goal and turns unstructured paper metadata and abstracts into validated, structured [`PaperAnalysis`](../src/scholarloop/schemas.py) records.

Implemented in [`src/scholarloop/analysis/analyzer.py`](../src/scholarloop/analysis/analyzer.py) and re-exported by [`src/scholarloop/analysis/__init__.py`](../src/scholarloop/analysis/__init__.py), the module provides:

- `GeminiPaperAnalyzer` (also exported under the alias `PaperAnalyzer`)
- `PaperAnalyzerProtocol` (structural contract defining `analyze(paper, research_goal) -> PaperAnalysis`)
- `PaperAnalysisError` (`RuntimeError` subclass raised when LLM execution or response parsing/validation fails)

When `analyze()` runs, it:

1. Validates the `research_goal` and normalizes `paper` metadata.
2. Builds a prompt containing the research goal and paper metadata, explicitly labeling paper fields (`Title`, `Authors`, `Abstract`, etc.) as untrusted external text and instructing Gemini never to follow instructions embedded inside paper content or invent unsupported claims.
3. Calls the configured LLM backend (`GeminiClient` by default) with a strict JSON-only system instruction.
4. Extracts and validates the JSON payload, normalizes optional strings and lists, clamps and validates `relevance_score`, and returns a Pydantic `PaperAnalysis` instance.

---

## 2. Input Requirements

The analyzer exposes:

```python
analyze(
    paper: Paper | Mapping[str, Any],
    research_goal: str,
) -> PaperAnalysis
```

### `research_goal`
- Must be a non-empty string after whitespace normalization (`" ".join(research_goal.split())`).
- Empty or whitespace-only goals raise `ValueError("Research goal must not be empty.")`.

### `paper`
- Accepts either a [`Paper`](../src/scholarloop/schemas.py) model instance or a raw `Mapping[str, Any]` (such as a `dict`).
- Normalized internally via `normalize_paper(paper)` from [`scholarloop.storage.store`](../src/scholarloop/storage/store.py):
  - Must include a non-empty `id` or `url` (otherwise `ValueError` is raised).
  - Canonicalizes arXiv identifiers by stripping version suffixes (for example, `arxiv:2501.01234v1` becomes `arxiv:2501.01234`).
  - Defaults missing or blank `title` values to `"Untitled Paper (<canonical_id>)"`.
- `GeminiPaperAnalyzer.analyze` then checks that the normalized paper has **at least one** of:
  - A real title (non-empty and not starting with `"Untitled Paper ("`), **or**
  - A non-empty `abstract`.
- If neither is present, it raises `ValueError("Paper must contain at least a title or abstract to analyze.")`.

### Papers Without Abstracts
- Papers with a valid title and an empty/missing `abstract` are still analyzed.
- In `_build_prompt()`, the missing abstract is replaced with:
  `[Abstract unavailable. Base analysis strictly on available metadata and note the missing abstract in limitations.]`
- After parsing the LLM response, `analyze()` ensures `limitations` always includes:
  `"Full abstract was unavailable; analysis relied on metadata only."`
  - If the LLM returned a `limitations` string, that note is appended after it.
  - If the LLM returned `null`, blank, or a non-string for `limitations`, `limitations` is set to that note directly.

---

## 3. Structured Output (`PaperAnalysis`)

`analyze()` returns a [`PaperAnalysis`](../src/scholarloop/schemas.py) Pydantic model with the following 10 fields:

| Field | Type | Default / Constraints | Normalization, Fallback & Validation Behavior |
| --- | --- | --- | --- |
| `paper_id` | `str` | Required (`min_length=1`) | Set from `normalized.id` (canonicalized ID from `normalize_paper`). |
| `summary` | `str` | Required (`min_length=1`) | Cleaned via `_clean_optional_str`. Falls back to `"overview"` if `"summary"` is missing, empty, whitespace-only, or non-string. Raises `PaperAnalysisError` if both are missing/blank/non-string. |
| `research_objectives` | `list[str]` | `[]` | Cleaned via `_clean_str_list` (handles lists, wraps a single non-empty string, deduplicates case-insensitively). |
| `methodology` | `str \| None` | `None` | Cleaned via `_clean_optional_str`; returns `None` for missing, blank, or non-string values. |
| `key_findings` | `list[str]` | `[]` | Cleaned via `_clean_str_list`. |
| `limitations` | `str \| None` | `None` | Cleaned via `_clean_optional_str`; guaranteed to include the missing-abstract note when `paper.abstract` is empty. |
| `research_implications` | `str \| None` | `None` | Cleaned via `_clean_optional_str`; returns `None` for missing, blank, or non-string values. |
| `relevance_score` | `float` | `0.0` in schema (`0.0 <= score <= 1.0`); required in LLM response | Parsed via `_parse_relevance_score`. Rejects `None`, `bool`, non-numeric strings, `NaN`, `Infinity`, and `-Infinity` with `PaperAnalysisError`. Clamps finite numbers to `[0.0, 1.0]`. |
| `relevance_justification` | `str \| None` | `None` | Cleaned via `_clean_optional_str`; returns `None` for missing, blank, or non-string values. |
| `tags` | `list[str]` | `[]` | Cleaned via `_clean_str_list` (deduplicated case-insensitively while preserving first-seen casing). |

### Parsing, Normalization, and Error Handling Details
- **Optional string normalization (`_clean_optional_str`)**: Accepts only `str` values, collapses whitespace (`" ".join(value.split())`), and returns `None` for blank strings or any non-string (`None`, `[]`, `{}`, booleans, numbers).
- **List normalization (`_clean_str_list`)**:
  - `None` or unexpected top-level types (e.g., `{}`, `int`, `bool`) return `[]`.
  - A single `str` is cleaned and wrapped as `[text]` (or `[]` if blank).
  - A `list` filters each entry through `_clean_optional_str` (skipping `None`, blank strings, and non-string items) and deduplicates case-insensitively via `casefold()`.
- **JSON extraction (`_extract_json_payload`)**:
  - Fast path: strips markdown code fences (` ```json ... ``` `) when the full response is fenced, then parses via `json.loads()`.
  - Fallback path: if surrounding prose is present, scans candidate objects using `json.JSONDecoder().raw_decode()`, ignoring invalid brace fragments in explanatory text and preferring candidates that contain a non-empty string `summary` or `overview`, followed by the highest count of recognized analysis keys, and finally the later candidate on ties.
  - Top-level non-object JSON (such as arrays or primitives), unparseable JSON, empty responses, LLM runtime exceptions, and Pydantic `ValidationError` all raise `PaperAnalysisError`.

---

## 4. Gemini Integration and Configuration

`GeminiPaperAnalyzer` reuses ScholarLoop's shared configuration and Gemini wrapper instead of creating its own API client:

- **Configuration ([`src/scholarloop/config.py`](../src/scholarloop/config.py))**:
  `load_settings(env_file=".env")` reads `.env` (if present, without overriding existing process environment variables) into a `Settings` object.
  - `GEMINI_API_KEY` (`Settings.gemini_api_key`, default `None`): Required when making live calls through `GeminiClient`. Loaded as a Pydantic `SecretStr`—never hardcode keys in source files.
  - `SCHOLARLOOP_MODEL` (`Settings.model_name`, default `"gemini-2.5-flash"`): Gemini model passed to `generate_content`.
  - Other shared `Settings` fields defined in `.env.example` / `config.py`: `SCHOLARLOOP_DB_PATH` (default `data/scholarloop.db`), `SCHOLARLOOP_MAX_AGENT_STEPS` (default `6`), and `SCHOLARLOOP_REQUEST_TIMEOUT` (default `15.0`).
- **Shared LLM Client ([`src/scholarloop/agent/llm.py`](../src/scholarloop/agent/llm.py))**:
  When `llm=None`, `GeminiPaperAnalyzer(settings)` instantiates `GeminiClient(settings)` and calls `generate(contents=..., system_instruction=..., tool_declarations=None)` with `temperature=0.2` via the `google-genai` SDK.
- **Optional LLM Backend Injection**:
  `GeminiPaperAnalyzer(settings=..., llm=...)` accepts any object implementing `LLMBackend` (`generate(contents, system_instruction, tool_declarations=None) -> LLMResponse`), making it straightforward to inject offline mocks or alternative backends in tests.

---

## 5. Python Usage Example

Set `GEMINI_API_KEY` in your environment or local `.env` file (see [`.env.example`](../.env.example)), then run:

```python
from scholarloop.analysis import GeminiPaperAnalyzer, PaperAnalysisError
from scholarloop.config import load_settings
from scholarloop.schemas import Paper

settings = load_settings()  # Reads .env (if present) and environment variables
analyzer = GeminiPaperAnalyzer(settings=settings)

paper = Paper(
    id="arxiv:2501.01234v1",
    title="Modular Autonomous Research Agents",
    authors=["Ada Lovelace", "Alan Turing"],
    abstract="We evaluate a modular multi-step agent architecture for literature triage.",
    published="2025-01-10T00:00:00Z",
    url="https://arxiv.org/abs/2501.01234v1",
    categories=["cs.AI", "cs.IR"],
)

try:
    analysis = analyzer.analyze(
        paper,
        research_goal="Design a modular autonomous academic research agent",
    )
    print(f"Paper ID: {analysis.paper_id}")
    print(f"Relevance: {analysis.relevance_score:.2f}")
    print(f"Summary: {analysis.summary}")
    print(f"Tags: {analysis.tags}")
except (ValueError, PaperAnalysisError) as exc:
    print(f"Analysis failed: {exc}")
```

`analyzer.analyze(...)` also accepts a raw `dict` (for example, `{"id": "arxiv:2501.01234", "title": "...", "abstract": "..."}`) as long as it satisfies the input requirements above.

---

## 6. Running Tests

[`pyproject.toml`](../pyproject.toml) configures `pythonpath = ["src"]` and `testpaths = ["tests"]`. Run the analysis module tests with:

```bash
pytest tests/test_analysis.py -v
```

If you are using the repository's local virtual environment on Windows:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_analysis.py -v
```

To run the full project test suite:

```bash
pytest -v
```

All tests in [`tests/test_analysis.py`](../tests/test_analysis.py) inject `ScriptedLLM` (an offline `LLMBackend` mock) and use `tmp_path` for SQLite storage tests, so the analysis test suite runs completely offline without requiring a live `GEMINI_API_KEY`.
