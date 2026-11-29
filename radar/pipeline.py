"""Pipeline steps: ingest -> build (dbt) -> export. Each step can run alone."""

from __future__ import annotations

import datetime as dt
import gzip
import json
import logging
import os
import shutil
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

import duckdb

from .sources import greenhouse, lever, make_session, simplify

log = logging.getLogger("radar")

ROOT = Path(__file__).resolve().parent.parent


class PipelineError(RuntimeError):
    pass


@dataclass(frozen=True)
class Paths:
    root: Path = ROOT

    @property
    def raw(self) -> Path:
        return self.root / "data" / "raw"

    @property
    def state(self) -> Path:
        return self.root / "data" / "state"

    @property
    def warehouse(self) -> Path:
        return self.root / "data" / "warehouse.duckdb"

    @property
    def site_data(self) -> Path:
        return self.root / "docs" / "data"

    @property
    def transform(self) -> Path:
        return ROOT / "transform"


def load_config(path: Path) -> dict:
    with open(path, "rb") as fh:
        return tomllib.load(fh)


# ------------------------------------------------------------------ ingest

def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")))
            fh.write("\n")
    tmp.replace(path)


def ingest(paths: Paths, config: dict, now: dt.datetime | None = None) -> dict:
    now = now or dt.datetime.now(dt.timezone.utc)
    fetched_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    session = make_session()

    results = [
        simplify.fetch(session, config.get("simplify", {}).get("feeds", []), fetched_at),
        greenhouse.fetch(session, config.get("greenhouse", {}).get("boards", {}), fetched_at),
        lever.fetch(session, config.get("lever", {}).get("sites", {}), fetched_at),
    ]
    primary = results[0]
    if not primary.records:
        raise PipelineError(f"primary source returned nothing: {primary.failed}")

    for result in results:
        write_jsonl(paths.raw / f"{result.source}.jsonl.gz", result.records)

    manifest = {"fetched_at": fetched_at, "sources": [r.summary() for r in results]}
    (paths.raw / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


# ------------------------------------------------------------------- state

STATE_SCHEMAS = {
    "postings_state": "posting_key VARCHAR, endpoint VARCHAR, company_name VARCHAR, category VARCHAR, first_seen_on DATE, seen_open_on DATE, last_seen_on DATE, closed_on DATE",
    "daily_counts": (
        "run_date DATE, open_postings BIGINT, new_postings BIGINT, "
        "closed_postings BIGINT, companies_hiring BIGINT"
    ),
}


def bootstrap(paths: Paths) -> None:
    """Make sure every file dbt reads exists, so a first run (or a run where an
    optional source failed) still builds."""
    paths.state.mkdir(parents=True, exist_ok=True)
    paths.raw.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    for name, schema in STATE_SCHEMAS.items():
        target = paths.state / f"{name}.parquet"
        if not target.exists():
            con.execute(f"CREATE TABLE t ({schema})")
            con.execute(f"COPY t TO '{target.as_posix()}' (FORMAT parquet)")
            con.execute("DROP TABLE t")
            log.info("created empty %s", target.name)
    con.close()
    for source in ("simplify", "greenhouse", "lever"):
        raw = paths.raw / f"{source}.jsonl.gz"
        if not raw.exists():
            write_jsonl(raw, [])


# ------------------------------------------------------------------- build

def failed_endpoints(paths: Paths) -> list[str]:
    """Endpoints that errored in the last ingest, as 'greenhouse:stripe' etc."""
    manifest_path = paths.raw / "manifest.json"
    if not manifest_path.exists():
        return []
    manifest = json.loads(manifest_path.read_text())
    out = []
    for src in manifest.get("sources", []):
        for key in src.get("failures", {}):
            out.append(src["source"] if src["source"] == "simplify" else f"{src['source']}:{key}")
    return sorted(set(out))


def dbt(paths: Paths, command: str, run_date: dt.date, extra: list[str] | None = None) -> None:
    variables = {
        "raw_dir": paths.raw.as_posix(),
        "state_dir": paths.state.as_posix(),
        "run_date": run_date.isoformat(),
        "failed_endpoints": failed_endpoints(paths),
    }
    env = {**os.environ, "RADAR_WAREHOUSE": paths.warehouse.as_posix()}
    exe = shutil.which("dbt") or str(Path(sys.executable).with_name("dbt"))
    cmd = [
        exe, command,
        "--project-dir", str(paths.transform),
        "--profiles-dir", str(paths.transform),
        "--vars", json.dumps(variables),
        *(extra or []),
    ]
    log.info("running dbt %s", command)
    proc = subprocess.run(cmd, env=env, cwd=paths.transform)
    if proc.returncode != 0:
        raise PipelineError(f"dbt {command} failed with exit code {proc.returncode}")


def build(paths: Paths, run_date: dt.date) -> None:
    bootstrap(paths)
    dbt(paths, "seed", run_date)
    dbt(paths, "build", run_date, ["--exclude", "resource_type:seed"])


# ------------------------------------------------------------------ export

def persist_state(paths: Paths, con: duckdb.DuckDBPyConnection) -> None:
    """Write the merged state back so tomorrow's run can diff against it."""
    for name in STATE_SCHEMAS:
        target = paths.state / f"{name}.parquet"
        tmp = target.with_suffix(".parquet.tmp")
        con.execute(f"COPY (SELECT * FROM main.{name} ORDER BY 1) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
        tmp.replace(target)


def export(paths: Paths) -> dict:
    from . import export as exporter

    con = duckdb.connect(str(paths.warehouse), read_only=True)
    try:
        manifest_path = paths.raw / "manifest.json"
        manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
        summary = exporter.write_site_data(con, paths.site_data, manifest)
        persist_state(paths, con)
    finally:
        con.close()
    return summary
