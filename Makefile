PYTHON ?= python3

test:
	PYTHONPATH=src $(PYTHON) -m pytest -q

example:
	PYTHONPATH=src $(PYTHON) examples/make_example_scan.py

figures: example
	PYTHONPATH=src $(PYTHON) scripts/make_figures.py
