.PHONY: install run ingest build export test serve docs clean

install:        ## install the package and dev tools
	pip install -e '.[dev]'

run:            ## full pipeline: ingest -> dbt build -> export
	python -m radar run

ingest build export:
	python -m radar $@

test:           ## unit + end-to-end tests (includes dbt data and unit tests)
	pytest -q

serve:          ## dashboard at http://localhost:8000
	python -m http.server 8000 --directory docs

docs:           ## dbt docs site (lineage graph) at http://localhost:8080
	cd transform && RADAR_WAREHOUSE=../data/warehouse.duckdb dbt docs generate --profiles-dir . && dbt docs serve --profiles-dir . --port 8080

clean:
	rm -rf data/raw data/warehouse.duckdb transform/target transform/logs
