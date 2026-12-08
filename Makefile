PY ?= .venv/bin/python
# mobile-journey-core is not on PyPI yet. Working on both? make setup CORE=../mobile-journey-core
CORE ?= git+https://github.com/msr2604/mobile-journey-core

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
