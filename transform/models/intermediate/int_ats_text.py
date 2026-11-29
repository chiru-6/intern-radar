"""Parse ATS descriptions with the tested helpers in radar/text.py:
plain text, pay range (normalised to hourly) and sponsorship language."""

import json

import pandas as pd

from radar.text import html_to_text, parse_pay, pay_from_lever, sponsorship_signal

COLUMNS = [
    "posting_id", "description_text", "pay_low", "pay_high", "pay_unit",
    "pay_hourly_low", "pay_hourly_high", "pay_source", "sponsorship_signal",
]


def _row(posting_id, description_raw, salary_range):
    text = html_to_text(description_raw)
    pay, pay_source = None, None
    if salary_range:
        pay = pay_from_lever(json.loads(salary_range) if isinstance(salary_range, str) else salary_range)
        pay_source = "structured" if pay else None
    if pay is None:
        pay = parse_pay(text)
        pay_source = "description" if pay else None
    return (
        posting_id,
        text or None,
        pay.low if pay else None,
        pay.high if pay else None,
        pay.unit if pay else None,
        pay.hourly_low if pay else None,
        pay.hourly_high if pay else None,
        pay_source,
        sponsorship_signal(text),
    )


def model(dbt, session):
    dbt.config(materialized="table")
    cols = "posting_id, description_raw, salary_range::varchar as salary_range"
    # dbt needs literal ref() arguments to build the DAG, so no loop here.
    frames = [
        dbt.ref("stg_greenhouse__jobs").project(cols).df(),
        dbt.ref("stg_lever__postings").project(cols).df(),
    ]
    src = pd.concat(frames, ignore_index=True)
    rows = [_row(*r) for r in src.itertuples(index=False, name=None)]
    out = pd.DataFrame(rows, columns=COLUMNS)
    for col in ("pay_low", "pay_high", "pay_hourly_low", "pay_hourly_high"):
        out[col] = out[col].astype("float64")
    for col in ("posting_id", "description_text", "pay_unit", "pay_source", "sponsorship_signal"):
        out[col] = out[col].astype("object")
    return out
