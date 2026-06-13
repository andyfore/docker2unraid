.PHONY: install install-dev test lint clean venv

VENV := .venv
PYTHON := $(if $(wildcard $(VENV)/bin/python),$(VENV)/bin/python,$(if $(wildcard $(VENV)/bin/python3),$(VENV)/bin/python3,python3))

venv:
	$(PYTHON) -m venv $(VENV)

install:
	$(PYTHON) -m pip install -e .

install-dev:
	$(PYTHON) -m pip install -e ".[dev]"

test:
	$(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m ruff check src tests

clean:
	rm -rf out/ .pytest_cache/ *.egg-info src/*.egg-info build dist .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
