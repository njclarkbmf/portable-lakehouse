PYTHON ?= python3
VENV ?= .venv
DBT_DIR ?= dbt_project

.PHONY: help install ingest dbt-build dagster-dev maintenance test lint doctor compose-up compose-down zip

help:
	@echo "Available targets:"
	@echo "  install       Install runtime, dev dependencies, and package in editable mode"
	@echo "  ingest        Run Bronze ingestion assets"
	@echo "  dbt-build     Run dbt build against the configured DuckLake catalog"
	@echo "  dagster-dev   Start the local Dagster webserver"
	@echo "  maintenance   Run DuckLake snapshot expiration and checkpoint SQL"
	@echo "  test          Run pytest suite"
	@echo "  lint          Run ruff and mypy checks"
	@echo "  doctor        Verify DuckDB, DuckLake extension, catalog, and data path"
	@echo "  compose-up    Start PostgreSQL 16 and MinIO via Docker Compose"
	@echo "  compose-down  Stop and remove Docker Compose containers"
	@echo "  zip           Create portable-lakehouse.zip excluding VCS, venv, and build artifacts"

install:
	$(PYTHON) -m pip install -r requirements.txt -r requirements-dev.txt
	$(PYTHON) -m pip install --no-deps -e .

ingest:
	$(PYTHON) -m portable_lakehouse.cli ingest

dbt-build:
	$(PYTHON) -m portable_lakehouse.cli build

dagster-dev:
	$(PYTHON) -m dagster dev -m portable_lakehouse.definitions

maintenance:
	$(PYTHON) -m portable_lakehouse.cli maintain

test:
	$(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m ruff check src tests scripts
	$(PYTHON) -m ruff format --check src tests scripts
	$(PYTHON) -m mypy src

doctor:
	$(PYTHON) -m portable_lakehouse.cli doctor

compose-up:
	docker compose up -d

compose-down:
	docker compose down

zip:
	$(PYTHON) -c "import os, zipfile; ex_d={'.git','.venv','venv','env','__pycache__','.pytest_cache','.mypy_cache','.ruff_cache','.dagster','dagster_home','target','dbt_packages','logs','lake','dist','build'}; ex_s=('.zip','.ducklake','.ducklake.wal','.duckdb','.duckdb.wal','.pyc'); ex_f={'.env','.env.local'}; zf=zipfile.ZipFile('portable-lakehouse.zip','w',zipfile.ZIP_DEFLATED); [zf.write(os.path.join(r,f),os.path.join('portable-lakehouse',os.path.relpath(os.path.join(r,f),'.'))) for r,dirs,files in os.walk('.') if not dirs.__setitem__(slice(None),sorted(d for d in dirs if d not in ex_d and not d.endswith('.egg-info'))) for f in sorted(files) if f not in ex_f and not f.endswith(ex_s)]; zf.close(); print('Created portable-lakehouse.zip')"
