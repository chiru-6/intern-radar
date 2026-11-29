import json
from pathlib import Path

import pytest
import requests

FIXTURES = Path(__file__).parent / "fixtures"


class FakeResponse:
    def __init__(self, payload=None, status=200):
        self._payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")

    def json(self):
        return self._payload


class FakeSession:
    """Routes URLs to fixture payloads; anything unknown is a 404."""

    def __init__(self, routes: dict[str, object]):
        self.routes, self.calls = routes, []

    def get(self, url, timeout=None):
        self.calls.append(url)
        for fragment, payload in self.routes.items():
            if fragment in url:
                if isinstance(payload, Exception):
                    raise payload
                return FakeResponse(payload)
        return FakeResponse(status=404)


def load(name):
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture
def routes():
    return {
        "listings.json": load("simplify_listings.json"),
        "boards/stripe/jobs": load("greenhouse_stripe.json"),
        "postings/plaid": load("lever_plaid.json"),
    }


@pytest.fixture
def config():
    return {
        "simplify": {"feeds": ["https://example.test/listings.json"]},
        "greenhouse": {"boards": {"stripe": "Stripe", "renamedco": "Renamed Co"}},
        "lever": {"sites": {"plaid": "Plaid"}},
    }
