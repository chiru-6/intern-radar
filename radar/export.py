"""Turn the marts into small JSON files the static dashboard loads."""

from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal
from pathlib import Path

import duckdb


def _clean(value):
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return value


def records(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    return [{c: _clean(v) for c, v in zip(cols, row)} for row in cur.fetchall()]


def table(con: duckdb.DuckDBPyConnection, sql: str) -> dict:
    """Column-oriented output: {"columns": [...], "rows": [[...], ...]} (smaller than records)."""
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    return {"columns": cols, "rows": [[_clean(v) for v in row] for row in cur.fetchall()]}


def _write(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False))
    tmp.replace(path)


KPIS = """
select
    any_value(run_date)                                                     as run_date,
    count(*) filter (where is_open)                                         as open_postings,
    count(distinct company_name) filter (where is_open)                     as companies_hiring,
    count(*) filter (where is_open and first_seen_on >= run_date - 6)          as new_last_7d,
    count(*) filter (where is_open and is_summer_2027)                      as summer_2027_open,
    count(*) filter (where is_open and is_us)                               as us_open,
    count(*) filter (where is_open and is_remote)                           as remote_open,
    count(*) filter (where is_open and accepts_masters)                     as masters_ok_open,
    count(*)                                                                as postings_tracked,
    sum(duplicate_count - 1)                                                as duplicates_merged
from fct_postings, (select max(run_date) as run_date from daily_counts)
"""


def write_site_data(con: duckdb.DuckDBPyConnection, out_dir: Path, manifest: dict) -> dict:
    kpis = records(con, KPIS)[0]

    summary = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "kpis": kpis,
        "daily": records(con, "select * from daily_counts order by run_date"),
        "sources": manifest.get("sources", []),
        "fetched_at": manifest.get("fetched_at"),
    }

    charts = {
        "weekly": records(con, """
            select week_start, category, new_postings from agg_weekly_new
            where week_start >= (select max(week_start) from agg_weekly_new) - interval 26 week
            order by week_start, category"""),
        "time_to_close": records(con, "select * from agg_time_to_close order by closed_postings desc"),
        "companies": records(con, """
            select company_name, open_postings, open_software, open_ai_ml_data, total_postings, median_days_open
            from agg_companies where open_postings > 0
            order by open_postings desc, company_name limit 25"""),
        "states": records(con, "select * from agg_states order by open_postings desc"),
        "skills": records(con, """
            select category, skill, skill_group, postings, described_postings, pct_of_postings
            from agg_skills order by category, postings desc"""),
        "pay": records(con, "select * from agg_pay order by postings_with_pay desc"),
        "sponsorship": records(con, "select * from agg_sponsorship order by category, open_postings desc"),
    }

    postings = table(con, """
        select
            company_name                         as company,
            title,
            category,
            array_to_string(locations, ' · ')    as locations,
            us_states                            as states,
            is_remote                            as remote,
            first_seen_on                        as posted,
            url,
            sponsorship,
            accepts_masters                      as masters,
            terms,
            pay_hourly_mid                       as pay,
            skills
        from fct_postings
        where is_open
        order by first_seen_on desc, company_name, title
    """)

    _write(out_dir / "summary.json", summary)
    _write(out_dir / "charts.json", charts)
    _write(out_dir / "postings.json", postings)
    return summary
