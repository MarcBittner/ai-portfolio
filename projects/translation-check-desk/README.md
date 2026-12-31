# Translation check desk

A small desk for machine-read, machine-translated certificates: discrete checks on every field (dates across era and day-first calendars, numbers, identifier check digit, reference places, glossary terms, leftover script, name against the order form), confidence routing to a reviewer, linguist approval, and an evaluation that holds back a new reader if a wrong field would pass unmarked.

Live: https://translation-check-desk.demo.tanglement.ai

All documents, names and numbers are made up. The readings are hand-written stand-ins for a model; no model, OCR engine or storage is used. Plain Python 3.11, no dependencies.

Run: `PYTHONPATH=src python3 -m checkdesk` then open http://localhost:8080. Test: `pip install -e '.[dev]' && pytest`.
