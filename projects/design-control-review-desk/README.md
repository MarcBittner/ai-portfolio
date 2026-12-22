# design-control-review-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://design-control-review-desk-demo.tanglement.dev

![review desk screen](docs/screenshot.png)

A software quality review desk for in-vitro diagnostic (IVD) and digital health releases. Before a release is approved, someone in quality has to show that every requirement reaches the architecture and a passing test on the release build, that risk controls exist and were verified, that third-party software (SOUP) and internal tools are accounted for, and that vulnerabilities and CAPAs are closed properly. This desk does that pass over a release's records, says what blocks it and builds the evidence packet.

All records, products and people are synthetic. It supports a quality approver and does not replace one, and it is not a regulatory determination.

## Try it in three minutes

1. **Variant calling pipeline 3.2** is loaded. It is not ready: a class C unit reviewed by its own author, a test that ran on an older build, a hazard with no control, an unvalidated tool and more.
2. Press **Record fix** on the stale test. The finding closes, the trace matrix row updates and the count drops.
3. Press **Draft note to the team** for a short plain-language summary, labelled with where it came from.
4. Press **Build audit evidence packet** for the traceability table, open findings and SOUP list.
5. Open **Clinician report portal 2.1** (a use-related risk with no usability evaluation) and **Variant classifier patch 1.4.1** (clean).

## Why it is built this way

- Rules decide, the model only words the note. Each finding comes from a plain tested function and names the clause it rests on.
- A model draft is shown only if it names no record and states no number that the findings do not contain, and does not call a blocked release ready.
- It works with no model at all; the tests never call one.

## Run it

```
pip install -e ".[dev]"
uvicorn dcreview.api:app --port 8080
pytest && ruff check src tests
```

## Technical details

Python 3.11, FastAPI, one static page. `src/dcreview/rules.py` holds the checks, `data.py` the synthetic records, `narrate.py` the optional model call (set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint). Recording a fix replays the change on a copy of the records, so nothing is stored.

Checks cover IEC 62304 (5.3, 5.5, 5.7, 7.1.3, 7.3, 8.1.2), ISO 14971 (7.2), ISO 13485 (4.1.6, 8.5.2), IEC 62366-1 (5.9) and the FDA premarket cybersecurity guidance. The code review independence rule is a site procedure, not a clause of the standard. The set is a slice chosen for the demo, not the full standards.
