"""Lever public postings API: api.lever.co/v0/postings/{site}?mode=json"""

from __future__ import annotations

import requests

from ..text import is_internship_title
from . import SourceResult, envelope, timed

API = "https://api.lever.co/v0/postings/{site}?mode=json"


def _is_internship(posting: dict) -> bool:
    commitment = ((posting.get("categories") or {}).get("commitment") or "")
    return is_internship_title(posting.get("text")) or is_internship_title(commitment)


@timed
def fetch(session: requests.Session, sites: dict[str, str], fetched_at: str, timeout: int = 30) -> SourceResult:
    result = SourceResult("lever")
    for site, name in sites.items():
        try:
            resp = session.get(API.format(site=site), timeout=timeout)
            resp.raise_for_status()
            postings = resp.json()
            if not isinstance(postings, list):
                raise ValueError("expected a JSON list")
        except (requests.RequestException, ValueError) as exc:
            result.failed[site] = str(exc)[:300]
            continue
        result.ok.append(site)
        for posting in postings:
            if _is_internship(posting):
                result.records.append(envelope("lever", site, name, fetched_at, posting))
    return result
