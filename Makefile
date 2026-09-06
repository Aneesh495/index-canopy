SHELL := /bin/bash
UV := uv run --locked
RUN ?= runs/demo
REVISION ?= $(shell git rev-parse HEAD)

.PHONY: bootstrap test demo acceptance verify release

bootstrap:
	uv sync --locked
	$(UV) playwright install --only-shell chromium

test:
	$(UV) ruff check canopy tests scripts
	$(UV) ruff format --check canopy tests scripts
	$(UV) python -m unittest discover -s tests

demo:
	$(UV) canopy demo --out $(RUN)/demo.json
	$(UV) canopy report $(RUN)/demo.json --out $(RUN)/report.html

acceptance:
	$(UV) canopy acceptance --revision $(REVISION) --out $(RUN)
	$(UV) python scripts/owned.py $(RUN)
	$(UV) python scripts/screens.py $(RUN)

verify:
	$(UV) canopy verify $(RUN)/evidence.json --revision $(REVISION)

release:
	gh workflow run release.yml --ref main -f tag=$(TAG)
