.PHONY: install dev seed smoke test lint fmt type check up down logs

API = services/api
PY = $(API)/.venv/bin/python

install:
	cd $(API) && uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e . --group dev

dev:
	cd $(API) && .venv/bin/uvicorn app.main:app --reload --port 8000

seed:
	cd $(API) && .venv/bin/python -m scripts.seed --reset

smoke:
	cd $(API) && .venv/bin/python -m scripts.smoke_loop

test:
	cd $(API) && .venv/bin/python -m pytest -q

lint:
	cd $(API) && .venv/bin/python -m ruff check app tests
	cd $(API) && .venv/bin/python -m ruff format --check app tests

fmt:
	cd $(API) && .venv/bin/python -m ruff format app tests && .venv/bin/python -m ruff check --fix app tests

type:
	cd $(API) && .venv/bin/python -m mypy app

check: lint type test

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f api
