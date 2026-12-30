# Lease and permit finding check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lease-finding-evidence-check.demo.tanglement.ai)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A finding about a solar project's lease or permit is only useful when the documents support it.
A model drafts findings here; code decides which ones stand, shows the line behind each, and
sends the rest to a person.

**Live demo: [lease-finding-evidence-check.demo.tanglement.ai](https://lease-finding-evidence-check.demo.tanglement.ai)**

The project, county, owner, documents and recorded drafts are made up. Some drafts are wrong on purpose.

## Try it

1. Press **Guided tour**, or **Run the review**: 6 supported, 1 needs a person, 1 rejected.
2. Change `120 feet` on the site plan to `160 feet` and run it again. The setback finding changes.
3. Quote a line and state a number under **Check a finding of your own**.
4. **Run the evaluation**: it counts each kind of fault separately and lists what gets through.

## How it works

| Step | What happens |
|---|---|
| Draft | Recorded model-style drafts, or a live model through a shared gateway |
| Verify | Code finds the quote, recomputes dates and rent, compares design figures with permit limits |
| Recover | A rejected draft goes back with the reason for one more try |
| Hand over | A poor scan or two documents that disagree go to a person |

The checker reads quotes and numbers, not meaning: a claim that reverses the sense of a correct
quote passes. The evaluation shows this.

The documents are text as if already read from scans; there is no OCR step here.

## Run it

```bash
pip install -e '.[dev]'
pytest
uvicorn leasecheck.api:app --app-dir src --port 8080
```
