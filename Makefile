PY = .venv/bin/python
REVISION = $(shell git rev-parse HEAD)
OUT ?= .local
CHROME_ARG = $(if $(CHROME),--chrome "$(CHROME)",)

.PHONY: bootstrap test demo acceptance verify release
bootstrap:
	python3.13 -m venv .venv
	$(PY) -m pip install --no-cache-dir -r requirements-dev.txt
	$(PY) -m pip install --no-deps --no-build-isolation -e .

test:
	$(PY) -m pytest -q

demo:
	$(PY) -m umpire.cli demo $(OUT)/desk

acceptance:
	$(PY) -m research.campaign $(OUT)/study --revision $(REVISION)
	$(PY) -m research.parity $(OUT)/study $(CHROME_ARG)
	$(PY) -m research.browser $(OUT)/desk $(OUT)/browser $(CHROME_ARG)
	$(PY) -m research.controls $(OUT)/desk > $(OUT)/controls.json
	$(PY) -m umpire.points > $(OUT)/points.json

verify:
	$(PY) -m umpire.cli verify $(OUT)/desk
	$(PY) -m research.verify $(OUT)/study $(REVISION)

release:
	$(PY) -m research.release $(OUT) $(REVISION)
