"""Command line entry point.

    radar ingest            fetch every source into data/raw/
    radar build             dbt seed + build (models and tests) into data/warehouse.duckdb
    radar export            write dashboard JSON to docs/data/ and persist state
    radar run               all three, in order
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sys
from pathlib import Path

from .pipeline import ROOT, Paths, PipelineError, build, export, ingest, load_config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="radar", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["ingest", "build", "export", "run"])
    parser.add_argument("--config", type=Path, default=ROOT / "radar.toml")
    parser.add_argument("--root", type=Path, default=ROOT, help="where data/ and docs/ live")
    parser.add_argument("--run-date", type=dt.date.fromisoformat, default=None,
                        help="date to stamp state changes with (default: today, UTC)")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    log = logging.getLogger("radar")
    paths = Paths(args.root.resolve())
    run_date = args.run_date or dt.datetime.now(dt.timezone.utc).date()

    try:
        if args.step in ("ingest", "run"):
            manifest = ingest(paths, load_config(args.config))
            log.info("ingest done: %s", json.dumps({s["source"]: s["records"] for s in manifest["sources"]}))
        if args.step in ("build", "run"):
            build(paths, run_date)
        if args.step in ("export", "run"):
            summary = export(paths)
            log.info("export done: %s", json.dumps(summary["kpis"]))
    except PipelineError as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
