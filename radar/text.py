"""Text helpers for job descriptions: HTML cleanup, pay-range parsing and
sponsorship-language detection. Pure functions, no I/O, so they are easy to test."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from html.parser import HTMLParser

# Hours used to turn annual/monthly/weekly pay into an hourly rate.
HOURS_PER_YEAR = 2080
HOURS_PER_MONTH = HOURS_PER_YEAR / 12
HOURS_PER_WEEK = 40

INTERN_TITLE = re.compile(r"\b(interns?|internships?|co-?ops?)\b", re.IGNORECASE)


def is_internship_title(title: str | None) -> bool:
    return bool(title and INTERN_TITLE.search(title))


class _TextExtractor(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "tr", "section"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(raw: str | None) -> str:
    """Strip tags from (possibly double-escaped) HTML and normalise whitespace.

    Greenhouse returns `content` HTML-escaped (`&lt;p&gt;`), so we unescape until stable."""
    if not raw:
        return ""
    text = raw
    for _ in range(3):
        unescaped = html.unescape(text)
        if unescaped == text:
            break
        text = unescaped
    parser = _TextExtractor()
    parser.feed(text)
    parser.close()
    out = "".join(parser.parts).replace("\xa0", " ")
    out = re.sub(r"[ \t\r\f\v]+", " ", out)
    out = re.sub(r"\s*\n\s*", "\n", out)
    return out.strip()


# ---------------------------------------------------------------- pay ranges

@dataclass(frozen=True)
class Pay:
    low: float
    high: float
    unit: str  # hour | week | month | year
    currency: str = "USD"

    @property
    def hourly_low(self) -> float:
        return round(self.low / _HOURS[self.unit], 2)

    @property
    def hourly_high(self) -> float:
        return round(self.high / _HOURS[self.unit], 2)


_HOURS = {"hour": 1, "week": HOURS_PER_WEEK, "month": HOURS_PER_MONTH, "year": HOURS_PER_YEAR}

_UNIT_WORDS = [
    (re.compile(r"^\s*(?:usd\s*)?(?:/|per|an|a)\s*(?:hour|hr)\b|^\s*(?:usd\s*)?hourly\b", re.I), "hour"),
    (re.compile(r"^\s*(?:usd\s*)?(?:/|per|a)\s*(?:week|wk)\b|^\s*(?:usd\s*)?weekly\b", re.I), "week"),
    (re.compile(r"^\s*(?:usd\s*)?(?:/|per|a)\s*(?:month|mo)\b|^\s*(?:usd\s*)?monthly\b", re.I), "month"),
    (re.compile(r"^\s*(?:usd\s*)?(?:/|per|a|an)\s*(?:year|yr|annum)\b|^\s*(?:usd\s*)?(?:annually|annual|yearly)\b", re.I), "year"),
]

_MONEY = r"\$\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?\s?([kK])?"
_RANGE = re.compile(_MONEY + r"\s*(?:-|–|—|to)\s*" + _MONEY)
_SINGLE = re.compile(_MONEY)


def _amount(whole: str, cents: str | None, k: str | None) -> float:
    value = float(whole.replace(",", ""))
    if cents:
        value += float(f"0.{cents}")
    if k:
        value *= 1000
    return value


def _unit_after(text: str, end: int) -> str | None:
    tail = text[end : end + 30]
    for pattern, unit in _UNIT_WORDS:
        if pattern.search(tail):
            return unit
    return None


def _guess_unit(value: float) -> str | None:
    """Infer the unit from magnitude when the text doesn't say."""
    if 10 <= value <= 200:
        return "hour"
    if 1_000 <= value <= 20_000:
        return "month"
    if 20_000 < value <= 400_000:
        return "year"
    return None


def _plausible(pay: Pay) -> bool:
    return pay.low <= pay.high and 10 <= pay.hourly_low <= 250 and pay.hourly_high <= 300


def parse_pay(text: str | None) -> Pay | None:
    """Find the first plausible USD pay range (or single figure) in a description.

    Handles "$40 - $55 per hour", "$8,000–$10,500/month", "$120k to $150k annually",
    "$45/hr". Figures that don't look like pay (a $10M funding round, a $50 stipend)
    are rejected by the plausibility check."""
    if not text:
        return None
    for m in _RANGE.finditer(text):
        low = _amount(*m.group(1, 2, 3))
        high = _amount(*m.group(4, 5, 6))
        unit = _unit_after(text, m.end()) or _guess_unit(high)
        if unit:
            pay = Pay(low, high, unit)
            if _plausible(pay):
                return pay
    for m in _SINGLE.finditer(text):
        value = _amount(*m.group(1, 2, 3))
        unit = _unit_after(text, m.end())
        if unit:  # a lone number needs an explicit unit to count
            pay = Pay(value, value, unit)
            if _plausible(pay):
                return pay
    return None


LEVER_INTERVALS = {
    "per-hour-wage": "hour",
    "per-week-salary": "week",
    "per-month-salary": "month",
    "per-year-salary": "year",
}


def pay_from_lever(salary_range: dict | None) -> Pay | None:
    """Lever exposes a structured salaryRange; prefer it over text parsing."""
    if not salary_range:
        return None
    unit = LEVER_INTERVALS.get(salary_range.get("interval") or "")
    low, high = salary_range.get("min"), salary_range.get("max")
    if not unit or low is None or high is None or (salary_range.get("currency") or "USD") != "USD":
        return None
    pay = Pay(float(low), float(high), unit)
    return pay if _plausible(pay) else None


# ------------------------------------------------------------- sponsorship

_CITIZEN = re.compile(
    r"(u\.?s\.? citizenship (?:is )?required|must be (?:a )?u\.?s\.? citizens?|"
    r"requires? u\.?s\.? citizenship|(?:active|obtain|eligible for)(?: an?)? (?:security|secret|ts/sci) clearance|"
    r"only u\.?s\.? citizens)",
    re.I,
)
_NO_SPONSOR = re.compile(
    r"((?:not|unable to|will not|won['’]t|cannot|can['’]t|does not|do not|doesn['’]t|no)\s+"
    r"(?:be\s+)?(?:able\s+to\s+)?(?:provide|offer|offering|providing|sponsor|support)\w*\s*(?:any\s+)?(?:employment\s+|work\s+)?"
    r"(?:visa\s+|immigration\s+)?(?:sponsor\w*)?"
    r"|without\s+(?:the\s+need\s+for\s+)?(?:current\s+or\s+future\s+|now\s+or\s+in\s+the\s+future\s+)?(?:employment\s+)?(?:visa\s+|immigration\s+)?sponsorship"
    r"|not\s+eligible\s+for\s+(?:visa\s+|immigration\s+)?sponsorship"
    r"|sponsorship\s+(?:is\s+)?not\s+(?:available|offered|provided))",
    re.I,
)
_SPONSOR_WORD = re.compile(r"sponsor", re.I)
_SPONSORS = re.compile(
    r"((?:will|can|able to|happy to|we)\s+(?:also\s+)?sponsor|visa\s+sponsorship\s+(?:is\s+)?(?:available|offered|provided)|"
    r"offers?\s+(?:visa\s+)?sponsorship|sponsorship\s+(?:is\s+)?available)",
    re.I,
)


def sponsorship_signal(text: str | None) -> str | None:
    """Classify sponsorship language in a description.

    Returns citizenship_required, no_sponsorship, sponsorship_available, or None
    when the description says nothing. Negative statements win over positive ones
    because descriptions often say "we cannot sponsor ... for this role"."""
    if not text:
        return None
    if _CITIZEN.search(text):
        return "citizenship_required"
    for m in _NO_SPONSOR.finditer(text):
        if _SPONSOR_WORD.search(m.group(0)):
            return "no_sponsorship"
    if _SPONSORS.search(text):
        return "sponsorship_available"
    return None
