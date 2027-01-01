PY ?= python3

.PHONY: runs timings test
runs:
	PYTHONPATH=src $(PY) -m tracer_train.runs
timings:
	PYTHONPATH=src $(PY) -m tracer_train.timings
test:
	ruff check src tests && pytest -q
