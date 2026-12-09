PY ?= .venv/bin/python
# Working on mobile-journey-core too? make setup CORE=../mobile-journey-core
CORE ?= mobile-journey-core

.PHONY: setup check lint types test

setup:            ## create the virtual environment and install with the dev tools
	python3 -m venv .venv
	$(PY) -m pip install -e "$(CORE)" 2>/dev/null || $(PY) -m pip install "$(CORE)"
	$(PY) -m pip install -e ".[dev]"

check: lint types test   ## everything CI runs

lint:
	$(PY) -m ruff check src tests

types:
	$(PY) -m mypy

test:
	$(PY) -m pytest
