"""Greenhouse public job board API: boards-api.greenhouse.io/v1/boards/{token}/jobs"""

from __future__ import annotations

import requests

from ..text import is_internship_title
from . import SourceResult, envelope, timed

API = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"


@timed
def fetch(session: requests.Session, boards: dict[str, str], fetched_at: str, timeout: int = 30) -> SourceResult:
    result = SourceResult("greenhouse")
    for token, name in boards.items():
        try:
            resp = session.get(API.format(token=token), timeout=timeout)
            resp.raise_for_status()
            jobs = resp.json().get("jobs", [])
        except (requests.RequestException, ValueError, AttributeError) as exc:
            result.failed[token] = str(exc)[:300]
            continue
        result.ok.append(token)
        for job in jobs:
            if is_internship_title(job.get("title")):
                result.records.append(envelope("greenhouse", token, name, fetched_at, job))
    return result
