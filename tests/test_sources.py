import requests

from radar.sources import greenhouse, lever, simplify

from .conftest import FakeSession

NOW = "2026-11-29T12:00:00Z"


def test_simplify_wraps_every_listing(routes):
    result = simplify.fetch(FakeSession(routes), ["https://example.test/listings.json"], NOW)
    assert len(result.records) == 6
    rec = result.records[0]
    assert rec["source"] == "simplify" and rec["fetched_at"] == NOW
    assert rec["record"]["id"] == "s1"
    assert not result.failed


def test_simplify_flags_bad_rows():
    session = FakeSession({"listings.json": [{"id": "x"}, "junk"]})
    result = simplify.fetch(session, ["https://example.test/listings.json"], NOW)
    assert result.records == []
    assert "2 listings missing required keys" in next(iter(result.failed.values()))


def test_greenhouse_keeps_only_internships_and_survives_bad_boards(routes):
    session = FakeSession(routes)
    result = greenhouse.fetch(session, {"stripe": "Stripe", "renamedco": "Renamed Co"}, NOW)
    titles = [r["record"]["title"] for r in result.records]
    assert titles == ["Software Engineer Intern (Summer 2027)", "Machine Learning Intern - Summer 2027"]
    assert result.ok == ["stripe"]
    assert "404" in result.failed["renamedco"]
    assert result.records[0]["company_name"] == "Stripe"


def test_lever_filters_on_commitment_and_handles_network_errors(routes):
    routes["postings/broken"] = requests.ConnectionError("boom")
    result = lever.fetch(FakeSession(routes), {"plaid": "Plaid", "broken": "Broken"}, NOW)
    assert [r["record"]["id"] for r in result.records] == ["a1b2"]
    assert "boom" in result.failed["broken"]
    assert result.summary()["endpoints_failed"] == 1
