"""Source connectors. Each yields raw records wrapped in a common envelope."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Iterator

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger("radar")

USER_AGENT = "intern-radar/0.1 (+https://github.com/chiru-6/intern-radar)"


def make_session(retries: int = 3, backoff: float = 1.0) -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = USER_AGENT
    return session


@dataclass
class SourceResult:
    """What one source produced in a run, kept for the pipeline-health panel."""

    source: str
    records: list[dict[str, Any]] = field(default_factory=list)
    ok: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    seconds: float = 0.0

    def summary(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "records": len(self.records),
            "endpoints_ok": len(self.ok),
            "endpoints_failed": len(self.failed),
            "failures": self.failed,
            "seconds": round(self.seconds, 2),
        }


def envelope(source: str, company_key: str, company_name: str | None, fetched_at: str, record: dict) -> dict:
    return {
        "source": source,
        "company_key": company_key,
        "company_name": company_name,
        "fetched_at": fetched_at,
        "record": record,
    }


def timed(fn):
    def wrapper(*args, **kwargs) -> SourceResult:
        start = time.monotonic()
        result: SourceResult = fn(*args, **kwargs)
        result.seconds = time.monotonic() - start
        log.info(
            "%s: %d records, %d ok, %d failed in %.1fs",
            result.source, len(result.records), len(result.ok), len(result.failed), result.seconds,
        )
        for key, err in result.failed.items():
            log.warning("%s/%s failed: %s", result.source, key, err)
        return result

    return wrapper


Iter = Iterator[dict[str, Any]]
