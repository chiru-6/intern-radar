import pytest

from radar.text import (
    html_to_text, is_internship_title, parse_pay, pay_from_lever, sponsorship_signal,
)


@pytest.mark.parametrize("text, expected", [
    ("The pay is $40 - $55 per hour", (40, 55, "hour")),
    ("Monthly stipend $8,000–$10,500/month", (8000, 10500, "month")),
    ("$120k to $150k annually", (120000, 150000, "year")),
    ("Base salary range: $45.00 - $52.50 USD hourly", (45, 52.5, "hour")),
    ("$45/hr plus housing", (45, 45, "hour")),
    ("$7,500 - $9,000", (7500, 9000, "month")),          # unit inferred from magnitude
    ("We raised $10M; pay is $30 - $35 an hour", (30, 35, "hour")),
])
def test_parse_pay(text, expected):
    pay = parse_pay(text)
    assert (pay.low, pay.high, pay.unit) == expected


@pytest.mark.parametrize("text", [
    "We raised $10M from investors",
    "$50 stipend for equipment",
    "No pay info here",
    "",
    None,
])
def test_parse_pay_rejects_non_pay(text):
    assert parse_pay(text) is None


def test_hourly_conversion():
    pay = parse_pay("$104,000 - $125,000 per year")
    assert (pay.hourly_low, pay.hourly_high) == (50.0, 60.1)


def test_lever_structured_salary():
    pay = pay_from_lever({"currency": "USD", "interval": "per-hour-wage", "min": 40, "max": 48})
    assert (pay.low, pay.high, pay.unit) == (40, 48, "hour")
    assert pay_from_lever({"currency": "CAD", "interval": "per-hour-wage", "min": 40, "max": 48}) is None
    assert pay_from_lever(None) is None


@pytest.mark.parametrize("text, expected", [
    ("We are unable to sponsor visas for this role", "no_sponsorship"),
    ("Must be authorized to work without current or future visa sponsorship.", "no_sponsorship"),
    ("Sponsorship is not available for this position", "no_sponsorship"),
    ("Company will not provide immigration sponsorship", "no_sponsorship"),
    ("This role requires U.S. citizenship", "citizenship_required"),
    ("Must be able to obtain a security clearance", "citizenship_required"),
    ("We will sponsor H-1B visas for successful candidates", "sponsorship_available"),
    ("Visa sponsorship is available", "sponsorship_available"),
    ("Great team, free lunch", None),
    (None, None),
])
def test_sponsorship_signal(text, expected):
    assert sponsorship_signal(text) == expected


def test_html_to_text_handles_escaped_html():
    raw = "&lt;p&gt;Hello &amp;amp; welcome&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Python&lt;/li&gt;&lt;li&gt;SQL&lt;/li&gt;&lt;/ul&gt;"
    assert html_to_text(raw) == "Hello & welcome\nPython\nSQL"


@pytest.mark.parametrize("title, expected", [
    ("Software Engineer Intern", True),
    ("Summer Internship 2027", True),
    ("Co-op, Data Science", True),
    ("Interns - ML", True),
    ("Internal Tools Engineer", False),
    ("International Sales Manager", False),
])
def test_is_internship_title(title, expected):
    assert is_internship_title(title) is expected
