.PHONY: install test demo dashboard verify
install:
	pip install -e .
test:
	PYTHONPATH=src python -m unittest discover -s tests -v
demo:
	PYTHONPATH=src python -m arbot evaluate arb/requests/ACR-0001-payments-modernization.yaml --today 2026-11-26 --reviews demo/reviews-partial.json
dashboard:
	PYTHONPATH=src python -m arbot dashboard --today 2026-11-26 --out docs/DASHBOARD.md
verify:
	PYTHONPATH=src python -m arbot ledger verify
