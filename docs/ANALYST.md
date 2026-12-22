# Local analyst services

## Import a sample and start the API

From the repository root, run the following commands. The first import needs
`frontend/data/jobs_real.json` or the JSONL alternative below.

```sh
uv sync --locked
uv run python -m scripts.import_analytics
uv run python -m app.dashboard --real --port 8787
```

The [dashboard](http://127.0.0.1:8787/?data=real#/analytics) reads the same
published JSON as GitHub Pages. Its three tabs work independently of the
database. The following local endpoints expose SQLite snapshots and the
query interpreter to API clients. The server listens on the loopback interface.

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
server accept `--db PATH`.

A sample alone cannot prove that a posting has closed. For an inventory,
add `--index PATH --at TIMESTAMP` to a JSONL import only when the collector
index covers the full population at that time. Active postings require matching
scrape timestamps.

| Local endpoint | Result |
| --- | --- |
| `GET /api/v1/snapshots` | Snapshot IDs, times, kinds and posting counts |
| `GET /api/v1/postings` | Latest sample or inventory |
| `GET /api/v1/postings?snapshot=ID` | Specific snapshot |
| `GET /api/v1/postings?history=1` | For inventories, also up to 30 earlier inventory times |
| `POST /api/analytics-chat` | Interpret a question with optional structured query context |

## ESCO occupations

Download the catalogue once, then reimport. The
[postings API](http://127.0.0.1:8787/api/v1/postings) returns the ranked
`occupation_candidates` for each job and the catalogue version in `esco`.

```sh
uv run python -m occupations.catalog
uv run python -m scripts.import_analytics
```

The downloader uses the European Commission ESCO occupation API with the version
from `skills.esco` (v1.2.1). It caches pages under `data/esco/` and keeps
occupations in ISCO groups 25, 35 and 1330 with English and Slovak names.
To use another local copy, pass `--occupations PATH` at import. Versions must match.

Version 2 combines ESCO titles and aliases with English and Slovak rules.
Each rule needs a title fragment and an excerpt from the job summary. Broad
titles can require extra ICT context, including known technology or domain
terms from the existing dictionary. Inspect the candidate’s `role_hint` for excerpts.
Rules never create skill links. Only existing known skills with an `esco_uri`
contribute to skill overlap. Raw job IDs, employers and review labels are
excluded from ranking.

An occupation needs a title signal or two matching skill links. When a rule
fires, the title component starts at 0.76 for general evidence or 0.90 for
a distinguishing specialty, plus 10% of the original title similarity.
Generic software development falls to a base of 0.58 when a narrower
development role has supporting evidence. Competing title-only matches
retain 67% of their similarity, or 87% for an exact preferred title.
Without a matching rule, original lexical scoring applies. The final score
weights title and duty evidence at 65% and skill overlap at 35%. Missing
links contribute zero. Scores express similarity, not probability.
Up to five candidates are stored. Candidates within 0.045 of the best
score share the lead. Exact ties are ordered by URI. Counts can overlap.

### Reproduce a local comparison

Keep the original snapshot in SQLite and the catalogue used to import it.
A local review JSON contains `snapshot_id`, `esco` and `records`. Each record
has `site`, `id`, `title`, `confidence`, a `primary` object with `code` and
`uri` (or null for no single role), and an `alternatives` list of occupations.
Run from the repository root with your own paths.

```sh
uv run python -m scripts.evaluate_occupations --reference data/db/reference.json --csv data/db/comparison.csv
```

The evaluator reads the baseline, checks the catalogue fingerprint and
reranks copies of the original jobs. It reports exact first choices,
acceptable alternatives, differences and abstentions. References outside
the loaded catalogue and multi-role or training records are counted
separately. A review set used to design rules measures fit on that set.
Use independently reviewed new postings to estimate performance on future data.

## Quality and AI Analyst

The importer records field consistency checks under `analyst_validation`.
The offline analyst evaluator excludes records marked for review. Original
`confidence` and `low_confidence` stay intact. The importer flags missing
pay periods separately. For an optional second pass with original text,
call `validate_export(job, source_text=text, evidence_client=client)` and
store the result in `job["analyst_validation"]`. Default imports use no model.

The chat API accepts Slovak questions and returns a structured query.
Free-form interpretation uses Ollama through `OLLAMA_URL` (default loopback
port 11434) and `OLLAMA_CHAT_MODEL` (default `qwen3:4b`). Send the local
server origin with the request. For example, with the server on port 8787

```sh
curl -H 'Origin: http://127.0.0.1:8787' -H 'Content-Type: application/json' \
  --data '{"question":"Koľko backendových ponúk spomína Python aj Docker?"}' \
  http://127.0.0.1:8787/api/analytics-chat
```

The response describes the requested operation and filters. The evaluation
scripts apply queries to test fixtures with Node.js. They reuse the existing
dashboard calculations and keep the additional chat logic in
`scripts/analyst_model.cjs`. For a model-free API check, run
`uv run python -m scripts.evaluate_analyst --mock-preview` and use port 8790
for both the origin and the request URL.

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
