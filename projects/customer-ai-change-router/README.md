# Customer AI change router

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live demo: https://customer-ai-change-router-demo.tanglement.ai

A bank is onboarding an enterprise AI platform that reads how work gets done and suggests what to automate. Every week the bank asks for something specific to it. Some requests belong in the shared product, some in a small hook plus the bank's own code, some in settings, and some in a separate bank-only package. Get that wrong and the product splits into one codebase per customer. Get the explanation wrong and the bank's executives, the bank's engineers and the core team each walk away with a different idea of what was promised.

This page does both jobs for each request: it decides where the work belongs, lists the checks a regulated bank needs before it is switched on, and writes the brief for each of the three audiences.

## What you see

1. Open the page and press **Mask account numbers in process transcripts**. It needs a core change and many customers would want it, so it goes **upstream behind a flag**. The customer-identifier check blocks switch-on.
2. Press **Send model calls to the bank's in-VPC endpoint**. Needs a core change that few others want: **a small hook in core, the bank's code in its own package**. Both the model and identifier checks block.
3. Press **Swap in the bank's fine-tuned ranking model**. No code at all, so it is **settings**, but a changed model still needs a model-risk sign-off before it goes live.
4. Read the three briefs under each result. The executive version is checked automatically: no sentence over 22 words and none of 15 technical terms. The engineers' and core team's versions carry the detail.
5. Fill in the form on the left with your own request and watch the route change when you move "other customers who would want it" from 2 to 4.

The scorecard at the bottom runs all 8 labelled requests. The router matches 8 of 8; sending everything to the core product matches 2 of 8.

## Quick start

    pip install -e .[dev]
    pytest -q
    PYTHONPATH=src python -m change_router.evaluate
    PYTHONPATH=src uvicorn change_router.api:app --port 8080

## Technical details

- Python 3.11, FastAPI, no database, no model calls, no network. The requests are synthetic.
- `route()` is four rules: core change and at least 3 other customers -> upstream; core change otherwise -> extension; no core change and only the customer's values -> configuration; else customer-only module.
- `checks()` adds blocking checks for a model change (model-risk validation), customer identifiers (redaction test and data-location review) and a core change (contract test with the flag off by default), and a non-blocking owner and review date for customer-only code.
- Day estimates are a planning formula, not a measurement: 2 base, +3 core, +2 model, +2 identifiers, +1 if new logic.
- `readability()` is a heuristic gate (sentence length and a term list), not a reading-level score.
- `python -m change_router.evaluate` exits 1 if any route differs from its label or any executive brief fails the plain-language check.
- Layout: `data.py` requests and routes, `engine.py`, `evaluate.py`, `api.py`, `static/index.html`, `tests/`.
