# Continuous controls monitor

Continuous controls monitoring for a governance, risk and compliance (GRC) program: compliance checks that run like tests. Each release's infrastructure and pipeline settings are checked by code against a library of control tests. Every test is mapped to SOC 2, ISO 27001, PCI DSS, HIPAA and NIST 800-53 (with a FedRAMP Moderate view). Failures block the release the way a failing unit test would, unless a named reviewer waives that one item with an expiry date.

Live demo: https://continuous-controls-monitor.demo.tanglement.ai

Everything is synthetic: the resources, the results and the controls. The control mapping is a short paraphrase made for the demo, not an official crosswalk, and nothing here is a certification.

## Try it (about 3 minutes)

1. Pick **Payments API release 4.18** and press **Run the pipeline gate**. The black panel is what a CI step would print, ending with exit code 1.
2. Click a failing check, for example **T05** (SSH open to the internet). You see the frameworks that one fix helps, the owner and the due date. Press **Draft fix note with model**. The note is accepted only if it names the resource, mentions no other test and uses no figure that is not in the finding.
3. Press **Waive for 30 days** on one failure. The gate re-runs: that item shows as waived with an expiry, the others still block. **Audit log** keeps the waiver.
4. Open **Customer questionnaire** and choose **Do you encrypt customer data at rest?**. The answer is built from the live test results, failures included, then the model rewords it. Try **Are you FedRAMP authorized?**: the demo declines to claim an authorization and says who must answer.
5. Open **Frameworks** for coverage per framework and per NIST family, including the requirements no test can cover. Open **Test the tests** to see each control test proven on a compliant and a non-compliant fixture. Switch to **Federal enclave candidate** to see the federal profile add FIPS-validated cryptography.

## Why this fits a staff engineer on a GRC platform

- It is one compliance capability owned end to end: a control library as data, an evaluation engine, a release gate, remediation items with owners and due dates, compliance status per framework and per NIST 800-53 family, a FedRAMP Moderate view, questionnaire answers and an audit log, behind one REST API and one page.
- The design keeps decisions in tested code and gives the model a narrow job (wording) with verifiers around it, which is the pattern for adding AI features to a compliance product without letting it state a control result.
- The control tests are proven against compliant and non-compliant fixtures, so the evidence they produce can be trusted the way a test suite is.
- It was built with AI coding agents under the same rules: small modules, tests first for the engine, lint and tests in CI.

## Why it is built this way

- Compliance evidence that is collected by hand goes stale. Tests that run on every release produce evidence that is current by construction.
- The model never decides a result. Code runs the tests and the gate. The model only phrases a fix note or a questionnaire answer, and code rejects the draft if it names an unknown test, invents a number, drops a failure, contradicts the verdict code computed, or says "all" or "every" when something fails. Whichever tier answered is shown; when no model answered, the plain text from the results stands.
- Honest boundaries: requirements with no automated test are listed as "manual only", authorization questions are never answered by the model, and waivers expire.

## Technical details

- Python 3.11, FastAPI, one static page. No database: runs, waivers and the audit log live in memory (bounded) and the container is stateless.
- `library.py`: 17 declarative control tests (resource type, field, operator, threshold, severity, owner, framework references) and three synthetic snapshots. `engine.py`: test evaluation (a missing field fails, it is never skipped), the CI gate (high and medium failures block; a waiver covers one test on one resource until its expiry date, at most 90 days), requirement status per framework, the FedRAMP family view, and the fixture self-test.
- `draft.py`: keyword retrieval from a question to tests, the plain answer, the prompts and the verifiers. `gateway.py`: one call to the shared LLM gateway (`LLM_GATEWAY_URL`), reporting the tier, model and latency that answered. Model calls run as background jobs so a slow CPU model does not hold a request.
- API: `POST /api/run`, `POST /api/run/{id}/waive`, `POST /api/run/{id}/draft/{test}/{resource}`, `POST /api/run/{id}/ask`, `GET /api/job/{id}`, `GET /api/selftest`, `GET /api/audit`, `GET /health`.
- Tests: `pytest -q` (engine, gate and waivers, verifiers, API with a fake gateway). Lint: `ruff check src tests`.
- Deploy: Dockerfile listens on `$PORT`, `/health` returns 200, 256 MB (`oracle.conf`).
