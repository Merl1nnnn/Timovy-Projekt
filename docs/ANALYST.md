# Analyst dashboard

## Open the published sample locally

From the repository root, run the following commands. The first import needs
`frontend/data/jobs_real.json` or the JSONL alternative below.

```sh
uv sync --locked
uv run python -m scripts.import_analytics
uv run python -m app.dashboard --real --port 8787
```

Open [local analytics](http://127.0.0.1:8787/?data=real&source=sqlite#/analytics).
The server listens on the loopback interface. The browser requests SQLite data only
when `source=sqlite` is set locally. [File mode](http://127.0.0.1:8787/?data=real#/analytics)
uses the same JSON as GitHub Pages. It works without the API. Pages supports
direct skill calculations and a sample chat question. Occupation suggestions need
a local import with the catalogue.

## Data flow

To use local parser output instead of the published sample, run
`uv run python -m scripts.import_analytics --input data/real/parsed/jobs.jsonl`.
The importer calls the team's real export in a temporary directory, including
the existing redaction and skill dictionary logic. Neither import path updates
source files or publishes anything. Reimport to see a new export or dictionary.
Existing JSON keeps its original skill metadata.

SQLite stores immutable samples in `data/db/skillminer.sqlite3`. Replaying an
identical import reuses its ID. A changed catalogue or validation result can
produce a new snapshot at the same time. The newest observation time wins,
then the latest insert. For JSONL, time defaults to the latest `parsed_at`.
Supply `--at` with a time zone if this is missing. Both the importer and
dashboard accept `--db PATH`.

A sample alone cannot prove that a posting has closed. For an inventory,
add `--index PATH --at TIMESTAMP` to a JSONL import only when the collector
index covers the full population at that time. Active postings require matching
scrape timestamps. The inventory view uses the last available observation per UTC day.

| Local endpoint | Result |
| --- | --- |
| `GET /api/v1/snapshots` | Snapshot IDs, times, kinds and posting counts |
| `GET /api/v1/postings` | Latest sample or inventory |
| `GET /api/v1/postings?snapshot=ID` | Specific snapshot |
| `GET /api/v1/postings?history=1` | For inventories, also up to 30 earlier inventory times |
| `POST /api/analytics-chat` | Interpret a question with optional context from the local UI |

## ESCO occupations

Download the catalogue once, then reimport and refresh [occupations](http://127.0.0.1:8787/?data=real&source=sqlite#/esco).

```sh
uv run python -m occupations.catalog
uv run python -m scripts.import_analytics
```

The downloader uses the European Commission ESCO occupation API with the version
from `skills.esco` (v1.2.1). It caches pages under `data/esco/` and keeps
occupations in ISCO groups 25, 35 and 1330 with English and Slovak names.
To use another local copy, pass `--occupations PATH` at import. Versions must match.

The ranker compares titles to official names and aliases. Some roles also have
rules requiring matching text in both the title and duties. Skill overlap uses
only known skills with an existing `esco_uri`. A posting needs title evidence
or at least two matching skill links. The score weights title evidence at 65%
and skill overlap at 35%. It measures similarity, not accuracy. If the export
has no skill links, the second component is zero. Inspect candidate evidence in
a posting's details. Up to five candidates are stored. Candidates within 0.045
of the best score share the lead, so occupation counts can overlap.

## Quality and AI Analyst

The importer records field consistency checks under `analyst_validation`.
Review flags exclude postings from analytic counts. Original `confidence` and
`low_confidence` stay intact. A missing pay period is flagged separately and the
existing dashboard convention assumes monthly pay. An asterisk marks seniority
estimated from experience. For an optional second pass with original text,
call `validate_export(job, source_text=text, evidence_client=client)` and
store the result in `job["analyst_validation"]`. Default imports use no model.

[AI Analyst](http://127.0.0.1:8787/?data=real&source=sqlite#/analyst) supports
direct calculations without a model. Free-form Slovak questions use Ollama
through `OLLAMA_URL` (default loopback port 11434) and `OLLAMA_CHAT_MODEL`
(default `qwen3:4b`). The model interprets the question. The browser calculates
counts, comparisons and salaries from the loaded postings. A missing model
leaves the direct calculations available.

## Offline checks

With Chromium installed for Playwright and Node.js available, run

```sh
uv run pytest -q
node --test tests/*.cjs
uv run python -m scripts.evaluate_analyst
uv run python -m scripts.evaluate_chat --fixture-only
```

The chat checks use fictional postings and reference replies. They verify the
query and calculation logic. Live model accuracy needs separate evaluation.
