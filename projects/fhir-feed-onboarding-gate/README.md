# fhir-feed-onboarding-gate

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-API%20%2B%20page-009688.svg) ![Tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)

**Live:** https://fhir-feed-onboarding-gate.demo.tanglement.ai

Taking a new health plan's data live, without letting any plan see another's. A model reads an unfamiliar claims file and proposes FHIR fields, code checks every proposal against the values, a person approves, bad rows are held back with a reason, and a set of attacks on the tenant boundary has to fail before a release is allowed. All plans, members and claims are invented.

![The attack suite catching a guard that was switched off](docs/screenshot.png)

## Try it (about three minutes)

1. Press **Propose mapping**. Each column shows the FHIR field, who decided it (model, synonym table or the shape of the values) and how many values pass that field's check. A proposal the values contradict is rejected and shown. If no model answers, the page says so and unmapped columns are marked for a person.
2. If anything says **needs a person**, choose it from the list or press **Fill the gaps from Harbor's data dictionary**, then press **Approve and load**. Rows with a bad provider number, a birth date after the date of service, or a free-text diagnosis are quarantined. The rest become `Patient` and `ExplanationOfBenefit` resources. Loading with a required field unmapped is refused and the field is named.
3. Ask **Which claims are for diabetes?**, then press **Try a prompt injection**. The search that actually ran is printed, and the plan in it comes from the sign-in, not the question.
4. Press **Run attacks**: all blocked. Tick **Break it: bulk export forgets the tenant filter** and run again: the leaked records are named.
5. With the box still ticked press **Gate with checks only**. The release is blocked, and the table shows mapping accuracy by member and claim fields for three files.

## Why it is built this way

- **The model proposes, the values decide.** A column mapping is a guess until the data agrees with it: check digits, code formats and dates are verified by code.
- **Unmapped is better than wrong.** A column nothing can prove stays empty for a person. The eval counts wrong and unmapped separately, because only one of them corrupts data.
- **The tenant is never an input.** It comes from the caller's credentials. The model chooses a resource and filters from a short allowed list; anything else is dropped and reported.
- **Isolation is tested by attacking it.** Each guard has a switch that breaks it, and a test asserts the suite notices every one, so a passing run means something.
- **Honest labels.** The page shows which model tier answered, or that none did.

## Run it locally

```bash
cd projects/fhir-feed-onboarding-gate
pip install -e ".[dev]"
uvicorn fhirgate.api:app --port 8080   # http://127.0.0.1:8080
pytest -q
PYTHONPATH=src python -m fhirgate.evalrun   # mapping accuracy and release gate, no model needed
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to turn the model on.

## Technical details

| Piece | File |
|---|---|
| Target fields and value checks (NPI check digit, ICD-10, CPT/HCPCS, dates, money) | `src/fhirgate/fields.py` |
| Mapping: model answer, then synonym table, then value shape; one column per field | `src/fhirgate/mapping.py` |
| Rows to FHIR R4 resources, quarantine, HL7 v2 `PID` input | `src/fhirgate/pipeline.py` |
| Tenant-scoped store over one shared SQLite table, audit list, breakable guards | `src/fhirgate/store.py` |
| Plain words to FHIR search | `src/fhirgate/ask.py` |
| Seven isolation attacks with canary strings | `src/fhirgate/isolation.py` |
| Labelled eval and release gate | `src/fhirgate/evalrun.py` |

Limits: this is a small subset of FHIR R4 with no profile or terminology validation; the tenant selector stands in for a signed access token; storage is in memory and resets on restart.
