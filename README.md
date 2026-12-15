# SkillMiner

A student team project for analysing IT job postings and mapping skills to ESCO. Requirements: [English SRS](docs/SRS_SkillMiner_EN.docx) · [Slovak SRS](docs/SRS_SkillMiner_SK.docx).

For the [analyst dashboard](docs/ANALYST.md), start with the published JSON or your own parser output.
The local import works independently of scraping and publishing.

## Download and run the backend

Download the repository with **Code → Download ZIP**, or clone it:

```sh
git clone https://github.com/Merl1nnnn/Timovy-Projekt.git
cd Timovy-Projekt
```

Requirements: [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com/), and [GitHub CLI](https://cli.github.com/) for publishing. Python 3.11 is selected by the project configuration. A GPU is optional; the default small model runs on CPU, but its extraction quality is limited.

Install dependencies and prepare configuration:

```sh
uv sync --locked
uv run playwright install chromium
cp .env.example .env
```

On Windows PowerShell, use `Copy-Item .env.example .env` instead of `cp` if needed. On Linux, missing browser system libraries can be installed with `uv run playwright install --with-deps chromium`.

Start Ollama if it is not already running, and download the model:

```sh
ollama serve
# In another terminal:
ollama pull qwen2.5:1.5b
```

Create the local demonstration sites and start their server:

```sh
uv run python -m mock_sites.generate
uv run python -m mock_sites.serve
```

Keep that server running. In another terminal, collect the mock pages, sign in to GitHub once, and run the parser:

```sh
uv run python -m scraper.run
gh auth login
uv run python -m parser.run
```

**When parsing finishes, results are automatically sent to the shared repository and GitHub Pages is updated.** Each participant must have write access to `Merl1nnnn/Timovy-Projekt`. Downloading the code alone does not grant permission to update the shared site. GitHub credentials remain on the participant's own computer.

The prototype collects from **local mock sites only**, not real Profesia or LinkedIn. Raw HTML is stored in `data/raw/`; extraction results in `data/parsed/jobs.jsonl`. The code includes the parser, normalisation, heuristic quality checks, mock-site generator and scraper. It does not yet implement the complete API, database, ESCO mapping or LLM validator described in the SRS; `app/` and `storage/` are placeholders.

### Real postings from Profesia.sk (experimental)

`scraper/profesia_live.py` downloads IT postings from the real Profesia.sk category *Informačné technológie* over plain HTTP:

```sh
uv run python -m scraper.profesia_live --limit 20
uv run python -m parser.run --real
```

- It checks `robots.txt`, waits at least 3 s (default) between requests, sends an identifying User-Agent and stops on HTTP 403/429.
- It is incremental. Already downloaded postings are skipped, and `--limit` caps new postings per run.
- Only the `<main id="detail">` block is stored. The contact section, contact person names, e-mail addresses and phone numbers are removed before saving.
- Real data lives in `data/real/` (git-ignored), separate from mock data. `parser.run --real` **never publishes automatically**. Publish manually with `scripts/publish_results.py --kind real` only after the team has confirmed permission to use the data.
- LinkedIn is intentionally not scraped: its terms prohibit automated access without permission.
- Real pages are longer than mock pages. With Ollama, set `OLLAMA_NUM_CTX=8192`.

#### Rules and evidence

Some facts are not left to the model, because it invents them (`parser/rules.py`):

- **title** comes from the page markup. **seniority** comes from a level named in the title; otherwise from the stated years of experience, as in the annotation guide (0–1 junior, 2–4 medior, 5–6 senior, 7+ lead). `seniority_source` says which (`title` or `experience`).
- **specialization** is the role, by the main content of the duties: Backend, Frontend, Fullstack, Mobile, DevOps/Cloud, Data/BI/ML, QA/Testing, Security, Sysadmin/Network, Support, ERP/CRM, Management/Analysis or Other. An unambiguous title (SAP, Tester, SOC, Administrator…) sets it by rule; otherwise the model decides.
- **ai_focus** is true when AI/ML is the product or the main subject of the work (developing, integrating or deploying AI systems, including infrastructure built for ML/AI workloads), and false when AI is only a tool, an advantage or one topic among many.
- **min_experience_years** is kept only if the page states the number; Profesia's own fields are the fallback.
- **English, German and Slovak** are found by rule, required or nice-to-have.
- **Communication** is added by rule when the requirements ask for communication skills ("dobré komunikačné schopnosti", "strong communication and stakeholder management skills", "ability to communicate clearly"). Duties, benefits and language levels ("Anglický jazyk na komunikatívnej úrovni") do not count. The model rarely named it: on the gold set the rule finds 26 of 27 postings that ask for it, with no false hits.
- Every skill needs **evidence**: a short quote from the page that names it, saved in `skill_evidence` and shown in the dashboard (click a skill in the job details). Skills without evidence move to `unsupported_skills`, which is not published.
- The page decides between required and nice-to-have (`parser/sections.py`): by section ("Nice to have", "Výhodou je") and by words in the sentence ("… is an advantage", "(optional)"). Skills named only among duties, benefits or the company description are dropped, and so are personality traits.

After a parser change, use `--force` to parse unchanged pages again.

#### Skill dictionary

The parser keeps every skill name the model returned in `skills_raw`: the raw spelling, why it was kept or dropped, and the quote. Canonical names are built from it at export time with `skills/dictionary.csv`, so changing the dictionary never needs a re-parse.

The dictionary has one row per spelling, so it can be edited in a spreadsheet:

| Column | Meaning |
| --- | --- |
| `raw` | a spelling; case, diacritics, spaces and punctuation are ignored (`Power automate` = `Power-Automate`) |
| `canonical` | the canonical name; for `split`, several names joined with `;` |
| `action` | `map`, `split` (`JavaScript/TypeScript` → JavaScript, TypeScript) or `drop` (not a skill) |
| `type` | only on the canonical row (`raw` = `canonical`): `technology`, `method`, `domain`, `certification`, `human_language`, `soft_skill` or `generic` |
| `parent` | optional family on the canonical row: `SAP S/4HANA` → `SAP` |
| `esco_uri` | optional ESCO skill URI on the canonical row |
| `source`, `note` | where the row came from, and why |

`tests/test_skill_dictionary.py` refuses a broken file: repeated spellings, an alias with its own type, a missing target or parent, a parent loop, a malformed ESCO URI.

```sh
uv run python -m skills.canonicalize data/real/parsed/jobs.jsonl --unknown data/real/skills_unknown.csv
uv run python -m scripts.evaluate --split dev --skill-dictionary
```

The first command reports how many skills the dictionary knows and writes the unknown ones, most frequent first, for review. The second compares gold and predictions through the dictionary, as the export does, and reports its coverage. Compare such reports only with reports made the same way. Part of the dictionary comes from the gold set's own names, so its coverage there is higher than on new postings.

The public JSON for real postings carries the canonical `required_skills` / `nice_to_have_skills`, quotes keyed by canonical name, and a `skills` list with the raw name, type, parent, ESCO URI, list and status (`known`, `unknown`, `dropped`) of each skill.

##### Reviewing unknown names

New names reach the dictionary only after a person has checked them:

```sh
uv run python -m skills.review suggest data/real/parsed/jobs.jsonl --out data/real/skills_review.csv
# a person fills in the decision column, then:
uv run python -m skills.review apply data/real/skills_review.csv --dry-run   # check only
uv run python -m skills.review apply data/real/skills_review.csv
```

`suggest` lists every unknown name, most frequent first, with how many postings use it, one quote and a suggestion with its reason in `hint`. It suggests an alias for the same name without a vendor, version or filler word (`IBM MQ`, `.NET 6/8`, `MQ systémov` → MQ, .NET, MQ), for a singular or plural (`LLMs` → LLM) and for a close spelling (`Windows serverov` → Windows Server). A close spelling must keep its acronyms, `+`, `#` and digits, so `OpenAPI` is not OpenAI and `Security+` is not Security. It also suggests a split when every part is known (`Kubernetes/OpenShift`), a parent when a new name starts with a known technology (`SAP MM` → SAP), and one new skill for several unknown spellings of it (`Hyper-V`, `Microsoft Hyper-V`). It refuses to overwrite an existing review file.

The file opens in Excel (UTF-8 with BOM). The reviewer fills `decision` only on the rows they checked and may correct `canonical`, `type`, `parent` and `note`:

| `decision` | Effect | Needs |
| --- | --- | --- |
| `alias` | another spelling of a skill | `canonical`: a known skill or a `new` one in the same file |
| `new` | a new skill | `type`; optional `parent`. If `canonical` differs from `raw`, both rows are added |
| `split` | several skills in one name | `canonical`: the names joined with `;` |
| `drop` | not a skill | an optional `note` saying why |

Rows without a decision are left for later. `apply` adds the decided rows to `skills/dictionary.csv` with source `review`, after checking the whole dictionary; if anything is wrong, it writes nothing and lists every error. A file saved back with `;` as the separator is read as well; a file not saved as "CSV UTF-8" is refused. Names already in the dictionary are skipped, so running `apply` twice changes nothing. The public data changes at the next export; no re-parse is needed.

##### ESCO links

[ESCO](https://esco.ec.europa.eu/) is the EU's multilingual classification of skills and occupations. The dictionary's `esco_uri` links a canonical skill to an ESCO skill, always from version **v1.2.1**:

```sh
uv run python -m skills.esco suggest data/real/parsed/jobs.jsonl --top 100 --out data/real/esco_review.csv
# a person writes yes or none in the decision column, then:
uv run python -m skills.esco apply data/real/esco_review.csv --dry-run
uv run python -m skills.esco apply data/real/esco_review.csv
```

`suggest` takes the most frequent canonical skills that have no link yet (generic terms are skipped) and asks the public ESCO API for skills with that name. It sends only skill names. Each row gives the best candidate's English and Slovak labels and the match: `exact` (the preferred label, as in "Python (computer programming)"), `alternative` (one of ESCO's other labels, often a broader skill: Git → "tools for software configuration management"), `partial` (found only by its words) or `none found`. `esco_uri` is filled in only for `exact` and `alternative`; other candidates are listed in `others`. Many technologies (Docker, Terraform, Kafka) have no ESCO skill. API answers are cached in `data/real/esco_cache.json`.

The reviewer writes `yes` to accept `esco_uri`, after pasting another ESCO skill URI there if a different one fits better, or `none` when ESCO has no such skill. `apply` writes the accepted URIs into the canonical rows of `skills/dictionary.csv`. It refuses an unknown skill, a malformed URI or a different link than the one already in the dictionary, and then writes nothing.

#### Daily collection on a server

`scraper/profesia_daily.py` only collects pages and never runs the parser. It is meant to run once a day, so data builds up over a longer period:

```sh
uv run python -m scraper.profesia_daily
```

Each run:

- walks the whole category list (about 60 pages) and records which postings are still listed (`last_seen`);
- downloads new postings;
- re-checks listed postings once every 7 days (`--refresh-days`). If the text changed, the new version replaces `<id>.html` and the previous one moves to `history/<id>/`;
- sets `removed_at` on postings missing from two complete list walks in a row, or answering 404;
- appends its statistics to `runs.jsonl`.

It writes to the same `data/real/raw/profesia/` as `profesia_live`, with the same politeness rules. The extra index fields (`first_seen`, `last_seen`, `checked_at`, `updated_at`, `removed_at`, `versions`) are ignored by the parser, and `profesia_live` works as before. The first run downloads the whole category (about 1,100 postings, roughly 1.5 h). Later runs take about 15–20 minutes.

#### Collection service on TUKE Coolify

`scraper/collector_server.py` wraps the daily collection in a small HTTP service for a container. It runs the collection every day at `COLLECT_AT_UTC` (default 03:30 UTC). After a start or redeploy it also runs right away if the last run began more than 20 hours ago. Every endpoint except `/health` needs `Authorization: Bearer <COLLECTOR_TOKEN>`, because the repository is public and the collected postings must not be:

| Endpoint | What it does |
| --- | --- |
| `GET /health` | `ok`, for the container health check |
| `GET /status` | posting counts, next run, the last 10 runs (failed runs have `error`) |
| `GET /download` | the whole `data/real/raw/` as `.tar.gz`; `?day=2026-11-30` or `?since=2026-11-30T12:00Z` (UTC) narrows it to postings first seen or updated then |
| `POST /collect` | starts a run now (`409` while one is running) |

The image (`deploy/collector.Dockerfile`) contains only the collector and `httpx`. Data lives in the named volume `collector-data`, mounted at `/app/data/real`.

1. Generate a token: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
2. In Coolify, create a new resource: **Public Repository** `https://github.com/Merl1nnnn/Timovy-Projekt`, branch `main`, build pack **Docker Compose**, Docker Compose Location `/deploy/compose.collector.yaml`.
3. In the resource's environment variables, set `COLLECTOR_TOKEN` (and optionally `COLLECT_AT_UTC`). Without a token of at least 16 characters, the service does not start.
4. Give the `collector` service a domain with port 8000, e.g. `https://skillminer-data.student.kpi.fei.tuke.sk:8000`, then deploy. The first collection starts immediately and is visible in the resource's logs.

Check progress and download the data (PowerShell, `curl.exe` is part of Windows):

```powershell
$h = "Authorization: Bearer <token>"
curl.exe -H $h https://skillminer-data.student.kpi.fei.tuke.sk/status
curl.exe -H $h https://skillminer-data.student.kpi.fei.tuke.sk/download -o server_raw.tar.gz
mkdir data/real/server_raw; tar xzf server_raw.tar.gz -C data/real/server_raw
# later, only what changed: one day, or everything since the last download
curl.exe -H $h "https://skillminer-data.student.kpi.fei.tuke.sk/download?day=2026-11-30" -o day.tar.gz
curl.exe -H $h "https://skillminer-data.student.kpi.fei.tuke.sk/download?since=2026-11-30" -o new.tar.gz
tar xzf new.tar.gz -C data/real/server_raw
```

The archive keeps the server layout: one file per posting (its latest version) and `history/<id>/` for older versions, not a folder per day. A posting stays listed for weeks, so per-day folders would hold copies of the same page. The dates are in `index.json` (`first_seen`, `last_seen`, `updated_at`, `removed_at`). `index.json`, `runs.jsonl` and `skipped.json` are always complete, so a partial archive can be unpacked over a full one.

Parse the unpacked postings in batches and put each batch on the site:

```powershell
$env:OLLAMA_NUM_CTX = "8192"
uv run python -m parser.run --collected --limit 50
uv run python -m scripts.publish_results --input data/real/server_parsed/jobs.jsonl --kind real
```

`--collected` reads `data/real/server_raw/raw/` and writes `data/real/server_parsed/`. Postings still online come first, newest first. Every run continues where the last one stopped and skips postings already parsed in `data/real/parsed/` with the same text. It never publishes by itself. Publishing adds the batch to the postings already on the site; for the same URL the newer result wins.

Extract it next to the local data, not over `data/real/raw/`. The gold set's postings may have newer versions on the server. The volume is the only copy, so download a backup from time to time. Deleting the resource together with its volume deletes the data.

Without Coolify, `deploy/skillminer-collect.service` and `.timer` run `scraper.profesia_daily` once a day under systemd. Copy them to `/etc/systemd/system/` and run `systemctl enable --now skillminer-collect.timer`.

#### Evaluate against the gold set

For gold validation, immutable JSON/Markdown/CSV reports, fixed dev/test cohorts and comparison of two saved runs, see [Evaluation guide](docs/EVALUATION.md). A synthetic demo runs locally without Ollama or real vacancy data.

The team hand-annotated 50 real postings (`data/real/gold/`, git-ignored). `scripts/evaluate.py` compares `data/real/parsed/jobs.jsonl` with them: accuracy per field, micro precision / recall / F1 for skills, and whether `low_confidence` really marks worse records.

```sh
uv run python -m parser.run --real
uv run python -m scripts.evaluate --json data/real/eval/report.json
```

The gold set is split by job ID into 30 **dev** and 20 **test** postings. The split is computed, so everyone gets the same one. Use `--split dev` to look at errors and tune rules or prompts. `--split test` reports totals only (no individual errors in report.md, errors.csv or report.json); run it rarely, to confirm a finished change. Without `--split`, all 50 are scored. `--split` and `--ids` cannot be combined.

`specialization` and `ai_focus` are scored when every gold record has them (the real gold set since its schema version 2, with roles from the list above). Gold roles must come from that list; an old role in a prediction simply counts as wrong.

### Automatic publishing settings

Defaults in `.env.example`:

```dotenv
AUTO_PUBLISH=true
SKILLMINER_REPOSITORY=Merl1nnnn/Timovy-Projekt
SKILLMINER_BRANCH=main
DATASET_KIND=synthetic
```

For local processing without uploading:

```sh
uv run python -m parser.run --no-publish
```

Alternatively set `AUTO_PUBLISH=false` in `.env`. `--limit N` processes at most N new postings; `--force` rebuilds local extraction output. A normal rerun skips already parsed URLs.

Published jobs are merged by `source_url`, preserving results submitted by other participants. For the same URL, the newer `parsed_at` wins. Concurrent updates are re-read and retried up to three times. Unchanged data creates no commit. Synthetic and real datasets cannot be mixed. Publishing is additive: rebuilding local output does not delete records already published by others.

If uploading fails, the command reports an error and keeps local results. Run the parser again to retry uploading without reprocessing existing URLs. A successful upload means the GitHub commit was accepted; the website updates after its deployment workflow completes.

## Public dashboard

**Live site: https://merl1nnnn.github.io/Timovy-Projekt/**

The static dashboard in `frontend/` supports search, filters, frequencies of required and nice-to-have skills, job details (short English summary, minimum experience and education), quality flags and CSV export. The interface is available in **Slovak, English and Ukrainian**, with **light and dark themes**. Preferences are saved in the browser. Job titles and extracted data remain in their original language.

A **Mock / Real** switch at the top selects the dataset. Mock data (lavender notice) comes from `frontend/data/jobs.json`; real Profesia.sk postings (green notice) come from `frontend/data/jobs_real.json`. Until real data is published, the Real view says so instead of showing anything. The choice is remembered and can be linked with `?data=real` or `?data=mock`.

The initial dataset contains **101 synthetic postings from local mock sites**. LLM results may contain errors. These are not statistics from the real labour market.

## How publishing works

Local NLP pipeline → public JSON in GitHub → GitHub Actions → GitHub Pages.

The laptop is needed only to process and upload new results. Published data stays available when the laptop is off. Each upload publishes a merged JSON snapshot; this is not a database or a realtime API.

The workflow in `.github/workflows/pages.yml` publishes only `frontend/` when that directory changes on `main`. GitHub Pages is configured to use GitHub Actions. To set this up in another repository, select **Settings → Pages → Build and deployment → Source: GitHub Actions**.

## Local preview

No frontend build step or JavaScript dependencies are required. Use Python 3.11 or newer:

```sh
python3 -m http.server 8765 --directory frontend
```

Open http://localhost:8765. Opening `index.html` through `file://` is not supported because the dashboard loads its JSON with `fetch`.

To see your local real postings in the Real view, export them first. `frontend/data/jobs_real.json` is git-ignored, so it cannot be committed by accident:

```sh
python3 scripts/export_results.py --input data/real/parsed/jobs.jsonl --kind real
```

## Publish local NLP results

Install [GitHub CLI](https://cli.github.com/) and sign in with write access to this repository:

```sh
gh auth login
python3 scripts/publish_results.py --input '/absolute/path/to/data/parsed/jobs.jsonl' --dry-run
```

Review `data/parsed/public_jobs.json` next to your input file, then publish:

```sh
python3 scripts/publish_results.py --input '/absolute/path/to/data/parsed/jobs.jsonl'
```

The script merges results into `frontend/data/jobs.json` (synthetic) or `frontend/data/jobs_real.json` (`--kind real`) on `main`, preserving jobs from other participants. The real file is created on its first publication. GitHub Actions then deploys the updated site. Earlier snapshots remain in Git history. Concurrent updates are retried; if all retries fail, local results remain available for a later upload.

Datasets are marked as synthetic by default. Use `--kind real` only after checking publication permissions and removing personal data upstream.

Authentication uses GitHub CLI or `GITHUB_TOKEN` with **Contents: write** access. Never put tokens in frontend files or commit them. The export includes only explicitly allowed fields, excludes raw HTML and `.env`, and redacts email addresses and international phone numbers. This is not complete anonymisation: names and other personal information must be removed in the processing pipeline before export.

To prepare JSON without making network requests:

```sh
python3 scripts/export_results.py --input '/absolute/path/to/jobs.jsonl'
```

## Tests

```sh
uv run pytest -q
```

The automated tests cover extraction, normalisation, rule-based salary fallback, quality checks, mock sites, the Chromium scraper, the real Profesia scraper (offline, on synthetic HTML), export redaction, shared-result merging, upload conflicts, automatic publishing, opt-out and local-data preservation on failure. Unit tests use fake LLM responses and do not require Ollama. Browser checks cover language and theme switching, saved preferences, filters and job details. Unit tests do not measure quality on real postings; use `scripts/evaluate.py` with the gold set for that.

## Local skill analytics prototype

Run `python3 -m http.server 8773 --bind 127.0.0.1 --directory frontend`, then open
`http://127.0.0.1:8773/?data=real#/analytics`. This local prototype reads the same
published snapshots as Job postings; it does not scrape, run an LLM or publish results.

Analytics uses deduplicated postings without a review flag. This filter does not imply human verification.
The sidebar links to Demand & skills, Technologies, Human languages, Salaries, Compare profiles,
ESCO occupations and AI Analyst. The technology and language views use the dictionary's
`type` field. Compare profiles uses independent requirements within the date range.
See [local analyst setup](docs/ANALYST.md) for SQLite history, occupation estimates and chat.
Demand includes frequent skill pairs, employer counts and required/nice-to-have shares.
Click a skill pair to add both skills to the current AND filter. Skill pairs leave out
languages, soft skills and general terms, and pairs found in fewer than 3 postings
(`analyticsHiddenPairTypes` and `analyticsPairMinPostings` in `frontend/analytics-ui.js`).
Real postings carry a type for each skill from the skill dictionary; the **Skill type**
filter then narrows the skill list, the top-skills chart and the required/nice-to-have
table to one type. Mock data has no types, so the filter is hidden there. Salary breakdowns
group the converted minima by seniority, city or work format and report salary coverage.
Profile comparison also shows how removing each required skill changes sample size.
Select any number of required/nice-to-have skill tags: every selected skill must occur
in the same posting. Real and synthetic selections are kept separately. Date filters,
median advertised minima, quartiles, salary distributions and matching postings update
without reloading. Salary observations are converted into the chosen currency and period before aggregation. Missing dates/pay
are excluded from the corresponding chart; processing dates are labelled as such.

The skill funnel shows the remaining postings and losses after each added tag.
Company-offer comparison accepts independent skills, role, seniority, city and gross
base salary, then reports the median gap, percentile and comparable sample size.
Two independent profiles can be compared by counts, companies, remote share and
salary quartiles, with their overlap shown explicitly. All comparison forms share
the selected dataset and dates; their requirements are independent of the main tags.
Settings stay in this browser, separately for real and synthetic data. Salary
comparisons use converted advertised minima, exclude explicitly net amounts,
and do not imply a causal pay premium. Roles require an
explicit role label or title wording; a programming language alone does not imply a role.

Currency conversion uses the dated local ECB snapshot in `frontend/data/exchange-rates.json`.
The same snapshot rates apply to all observations; this is not historical FX analysis.
Refresh it locally with `python3 scripts/update_exchange_rates.py`, then reload the page.
The browser reads only the local file and makes no external rate requests.
Annual salary = monthly × 12; hourly estimates use 52 weeks/year and 40 h/week for
`full_time` or 20 h/week for `part_time`. Unknown employment types cannot be converted
between hourly and monthly/yearly pay. Missing legacy pay periods remain monthly.
Bonuses and taxes are not estimated. Charts show salary sample coverage and exclude
amounts with missing currency rates or required working hours. Posting rows retain
the original advertised amount alongside the converted estimate.

Run the frontend checks with `node --test tests/test_jobs_model.cjs tests/test_analytics_model.cjs tests/test_frontend_assets.cjs`.
These checks also run in GitHub Actions on pull requests to `main`.
GitHub Pages continues to publish only from `main`; after merging, the existing workflow
uploads the complete `frontend` directory, including analytics modules and the local
exchange-rate snapshot. Analytics needs no backend service, API keys or local `.env`.
