"""SimplifyJobs community internship lists (github.com/SimplifyJobs)."""

from __future__ import annotations

import requests

from . import SourceResult, envelope, timed

REQUIRED_KEYS = {"id", "company_name", "title", "active", "date_posted", "locations", "url"}


@timed
def fetch(session: requests.Session, feeds: list[str], fetched_at: str, timeout: int = 60) -> SourceResult:
    result = SourceResult("simplify")
    for url in feeds:
        try:
            resp = session.get(url, timeout=timeout)
            resp.raise_for_status()
            listings = resp.json()
            if not isinstance(listings, list):
                raise ValueError(f"expected a JSON list, got {type(listings).__name__}")
        except (requests.RequestException, ValueError) as exc:
            result.failed[url] = str(exc)[:300]
            continue
        bad = 0
        for item in listings:
            if not isinstance(item, dict) or not REQUIRED_KEYS <= item.keys():
                bad += 1
                continue
            result.records.append(
                envelope("simplify", "simplify", item.get("company_name"), fetched_at, item)
            )
        if bad:
            result.failed[f"{url}#schema"] = f"{bad} listings missing required keys"
        result.ok.append(url)
    return result
