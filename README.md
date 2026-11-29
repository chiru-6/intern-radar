# Intern Radar

[![CI](https://github.com/chiru-6/intern-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/chiru-6/intern-radar/actions/workflows/ci.yml)
[![Daily pipeline](https://github.com/chiru-6/intern-radar/actions/workflows/pipeline.yml/badge.svg)](https://github.com/chiru-6/intern-radar/actions/workflows/pipeline.yml)

A daily data pipeline that collects internship postings, cleans and deduplicates them, tracks each one from open to closed, and publishes the trends to a dashboard.

**Live dashboard: [chiru-6.github.io/intern-radar](https://chiru-6.github.io/intern-radar/)**

It answers the questions I had during my own internship search: who is hiring right now, where, for which skills, what it pays, which postings say anything about visa sponsorship, and how fast roles close once they're posted.

## What it does

```mermaid
flowchart LR
  subgraph Sources
    S[SimplifyJobs lists<br/>17k+ listings]
    G[Greenhouse boards<br/>30 companies]
    L[Lever sites<br/>6 companies]
  end
  subgraph "radar ingest (Python)"
    I[fetch with retries<br/>per-endpoint fault isolation<br/>raw gzipped JSONL + manifest]
  end
  subgraph "dbt on DuckDB"
    ST[staging<br/>typed, one view per source]
    IN[intermediate<br/>text parsing · locations · dedupe · skills]
    M[marts<br/>fct_postings · postings_state · aggregates]
  end
  subgraph "radar export"
    J[dashboard JSON]
    P[state parquet<br/>committed back to repo]
  end
  S & G & L --> I --> ST --> IN --> M --> J --> D[Static dashboard<br/>GitHub Pages]
  M --> P -. tomorrow's run .-> M
```

A GitHub Actions cron runs the whole thing every morning, commits the new state, and redeploys the dashboard.

## Results from the first run (Nov 29, 2026)

| | |
|---|---|
| Raw listings ingested | 17,641 |
| Unique postings after dedupe | 15,108 (2,533 duplicates merged) |
| Open right now | 4,810 at 1,430 companies |
| Open for Summer 2027 | 2,199 |
| Open to Master's students | 1,835 |
| Free-text locations resolved to city/state/country | 99.9% |

## Engineering decisions

**Land raw, transform in SQL.** Ingestion only fetches and wraps each record in an envelope (`source`, `company_key`, `fetched_at`, `record` as JSON). All parsing happens in dbt, so a schema change at a source is a model fix, not a re-fetch.

**One bad endpoint never breaks the run.** Each Greenhouse board and Lever site is fetched independently with retries and backoff. Failures are recorded in a run manifest and shown on the dashboard's pipeline-health panel. Only the primary source (Simplify) failing stops the run.

**Deduplication.** The same role is often posted several times ("Software Engineer Intern" and "Software Engineer Intern - Summer 2027" at "Acme" and "Acme Inc."), and big-company roles appear in both Simplify and the company's own board. Postings are keyed on normalised company + normalised title + the *set* of normalised locations. The surviving row is the open one with the richest data (a full description beats a list entry), and facts only a duplicate knows (earliest posting date, pay, degree requirements, sponsorship flag) are carried over from the group.

**Location normalisation.** About 1,600 distinct location strings ("SF", "Texas", "Remote in USA", "Toronto, ON, CAN", "Arlington County, Arlington, VA") are resolved with seed tables (US states, Canadian provinces, country and city aliases) into city, state, country and a remote flag.

**State across runs (slowly changing lifecycle).** `postings_state` full-outer-joins today's postings with yesterday's state, which is stored as parquet in the repo:

- a posting that disappears from its feed is closed today
- one the source marks inactive is closed today
- one that comes back is reopened
- **if an endpoint failed this run, its missing postings are not closed.** Without this guard, a single Greenhouse timeout would "close" every posting at that company.

Re-running on the same day is idempotent: today's row in `daily_counts` is replaced, not duplicated.

**Not trusting source timestamps.** Simplify's `date_updated` looked like a close date, but checking the data showed most listings would "close" within an hour of posting by that measure. So time-to-close only counts postings the pipeline itself watched go from open to closed. The chart starts empty and fills in as daily runs accumulate, which is the honest version.

**Text extraction is plain, tested Python.** Pay ranges (`$40 - $55 per hour`, `$8,000–$10,500/month`, `$120k to $150k annually`, normalised to hourly at 2,080 hours a year) and sponsorship language ("unable to sponsor", "without current or future visa sponsorship", "requires U.S. citizenship") are parsed in `radar/text.py` and called from a dbt Python model. Lever's structured `salaryRange` is preferred when present. A plausibility check rejects figures that aren't pay ($10M funding rounds, $50 equipment stipends).

## Testing

```
pytest -q        # 37 tests
```

- **Parser tests** for pay, sponsorship, HTML cleanup and internship-title detection.
- **Connector tests** against recorded API fixtures, including 404s and network errors.
- **End-to-end test over two simulated days**: day 1 checks dedupe across sources, location parsing, pay, skills and sponsorship. On day 2 one posting is marked closed, one vanishes and one Lever board errors, and the test checks the right postings close, the failed board's posting stays open, and the daily counts are correct.
- **dbt data tests** (32), run on every build: uniqueness, not-null, accepted values, referential integrity, pay sanity, and "no open posting is lost".
- **dbt unit tests** for the lifecycle logic in `postings_state` (open → closed → reopened, and failed-endpoint protection).

The daily pipeline runs `dbt build`, so a data test failure stops the run before bad numbers reach the dashboard.

## Run it locally

```bash
git clone https://github.com/chiru-6/intern-radar && cd intern-radar
pip install -e '.[dev]'
python -m radar run          # ingest -> dbt build -> export (about a minute)
make serve                   # dashboard at http://localhost:8000
make docs                    # dbt docs and lineage graph at http://localhost:8080
```

Steps can also run separately: `python -m radar ingest | build | export`. Sources are configured in `radar.toml`; add a Greenhouse board token or Lever site name there to track another company.

## Project layout

```
radar/
  sources/          simplify.py · greenhouse.py · lever.py (fetch + envelope)
  text.py           pay / sponsorship / HTML parsing
  pipeline.py       ingest, state bootstrap, dbt runner, export
  export.py         marts -> dashboard JSON
transform/          dbt project (DuckDB)
  models/staging/       one typed view per source + state
  models/intermediate/  int_ats_text (Python), locations, dedupe, skills
  models/marts/         fct_postings, postings_state, daily_counts, agg_*
  seeds/                states, provinces, countries, location aliases, skills patterns
  tests/                singular + generic data tests
data/state/         lifecycle state carried between runs (committed by the bot)
docs/               static dashboard (vanilla JS + SVG, no build step)
tests/              pytest suite + API fixtures
```

## Limitations

- Skills and pay come only from postings with a full description (the Greenhouse and Lever boards). Simplify lists don't include descriptions.
- Most postings say nothing about sponsorship. The dashboard shows them as "Not stated", not as "no".
- Skill matching is keyword-based (regex patterns in `seeds/skills.csv`), so "Go" or "R" can occasionally match ordinary words.

## Stack

Python 3.12 · DuckDB · dbt-core with dbt-duckdb (SQL and Python models, data and unit tests) · GitHub Actions (CI and daily cron) · GitHub Pages · vanilla JS + SVG
