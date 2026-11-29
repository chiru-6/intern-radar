"""End to end: ingest fixtures -> dbt build (models + data tests + unit tests) -> export,
then a second day where postings close, to check state carries across runs."""

import datetime as dt
import json

import duckdb
import pytest
import requests

from radar import pipeline

from .conftest import FakeSession


@pytest.fixture
def run(tmp_path, routes, config, monkeypatch):
    paths = pipeline.Paths(tmp_path)

    def _run(day: str, routes=routes):
        monkeypatch.setattr(pipeline, "make_session", lambda: FakeSession(routes))
        pipeline.ingest(paths, config, now=dt.datetime.fromisoformat(day + "T12:00:00+00:00"))
        pipeline.build(paths, dt.date.fromisoformat(day))
        return pipeline.export(paths)

    return paths, _run


def query(paths, sql):
    con = duckdb.connect(str(paths.warehouse), read_only=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def test_day_one(run):
    paths, go = run
    summary = go("2026-11-29")

    # 6 Simplify + 2 Greenhouse + 1 Lever rows -> 7 unique postings:
    # Acme was posted twice ("Inc." + term suffix, locations reordered) and
    # Stripe's role is on both Simplify and Greenhouse.
    assert summary["kpis"]["postings_tracked"] == 7
    assert summary["kpis"]["duplicates_merged"] == 2
    assert summary["kpis"]["open_postings"] == 7

    stripe = query(paths, """
        select source, sources, sponsorship, pay_hourly_low, pay_hourly_high, skills, locations
        from fct_postings where company_name = 'Stripe' and title like 'Software%'""")[0]
    source, sources, sponsorship, low, high, skills, locations = stripe
    assert source == "greenhouse" and sources == ["greenhouse", "simplify"]  # richer row wins
    assert sponsorship == "no_sponsorship"
    assert (low, high) == (50, 60)
    assert {"Python", "Go", "AWS", "SQL", "React", "APIs"} <= set(skills)
    assert locations == ["San Francisco, CA", "New York, NY"]

    plaid = query(paths, "select pay_hourly_low, sponsorship, locations from fct_postings where company_name='Plaid'")[0]
    assert plaid == (50.0, "sponsorship_available", ["Toronto, Canada"])

    labels = dict(query(paths, "select raw_location, location_label from int_posting_locations"))
    assert labels["SF"] == "San Francisco, CA"
    assert labels["Texas"] == "TX"
    assert labels["Remote in USA"] == "Remote (United States)"
    assert labels["Remote - US"] == "Remote (United States)"
    assert labels["London, UK"] == "London, United Kingdom"
    assert labels["Toronto, ON, CAN"] == "Toronto, Canada"

    initech = query(paths, "select category, sponsorship from fct_postings where company_name='Initech'")[0]
    assert initech == ("Quant", "citizenship_required")

    site = paths.site_data
    charts = json.loads((site / "charts.json").read_text())
    assert any(r["skill"] == "Python" and r["category"] == "All" for r in charts["skills"])
    postings = json.loads((site / "postings.json").read_text())
    assert len(postings["rows"]) == 7 and "url" in postings["columns"]
    assert (paths.state / "postings_state.parquet").exists()


def test_day_two_closes_and_keeps_failed_boards(run, routes):
    paths, go = run
    go("2026-11-29")

    day2 = dict(routes)
    listings = [dict(x) for x in routes["listings.json"]]
    for item in listings:
        if item["id"] == "s3":
            item["active"] = False                   # Globex marked closed by the source
    day2["listings.json"] = [x for x in listings if x["id"] != "s6"]  # Umbrella vanished
    day2["postings/plaid"] = requests.ConnectionError("lever down")          # Plaid board errors
    summary = go("2026-12-03", routes=day2)

    closed = dict(query(paths, "select f.title, s.closed_on from postings_state s join fct_postings f using (posting_key)"
                               " where s.closed_on is not null"))
    gone = query(paths, "select closed_on from postings_state where endpoint = 'simplify'"
                        " and posting_key not in (select posting_key from fct_postings)")
    assert closed == {"Hardware Engineering Intern": dt.date(2026, 12, 3)}
    assert gone == [(dt.date(2026, 12, 3),)]

    # Plaid's posting is missing because its board failed -> still open in state.
    plaid = query(paths, "select closed_on, last_seen_on from postings_state where endpoint = 'lever:plaid'")
    assert plaid == [(None, dt.date(2026, 11, 29))]

    days = query(paths, "select run_date, open_postings, closed_postings from daily_counts order by 1")
    assert days == [(dt.date(2026, 11, 29), 7, 0), (dt.date(2026, 12, 3), 5, 2)]   # Plaid still counts as open
    assert summary["kpis"]["open_postings"] == 4   # Plaid is not in today's feeds

    ttc = query(paths, "select category, closed_postings, median_days from agg_time_to_close where category = 'All'")
    assert ttc[0][1] == 2
