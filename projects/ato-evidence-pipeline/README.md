# ATO evidence pipeline

Authorization paperwork built from live cloud evidence. Findings from AWS Security Hub and AWS Config style exports go in. Out come NIST 800-53 control status, System Security Plan (SSP) statements, a Plan of Action and Milestones (POA&M), a readiness reading and a CI gate, all from the same data, so the documents are never older than the scan.

Live demo: https://ato-evidence-pipeline-demo.tanglement.dev

Everything is synthetic: the account, the findings and the controls. The control mapping is a short paraphrase for the demo, not an official crosswalk, and nothing here grants or claims an authorization.

## Try it (about 3 minutes)

1. Pick **Claims portal account, as found** and press **Run the scan**. The black panel is what a CI step prints. High-severity weaknesses block, and the exit code is 1.
2. Open **POA&M**. Each failure is an item with the NIST controls it touches, the Security Hub or Config rule that found it, an owner, a scheduled completion date set by severity (30, 90 or 180 days) and milestones. Download the CSV.
3. Open **SSP statements** and pick a partly met control such as **SC-28**. Press **Reword with model**. The wording is kept only if code verifies it: it must name the control and its status, cite no figure that is not in the facts, name every failing resource and avoid overstating words. Otherwise the plain statement stands and the page says why.
4. Pick **Pull request: Terraform plan** and scan. The gate stops the merge before the weakness reaches the account. Then scan **after the sprint**: the package is ready to submit with one scheduled item.
5. Open **Controls and readiness** for status per control, and **Test the checks** to see every check proven on a passing fixture, a failing fixture and a missing field.

## Why it is built this way

- Authorization documents written by hand go stale between assessments. Statements generated from current evidence stay true, and continuous monitoring becomes a by-product of the pipeline.
- Decisions stay in tested code: whether a control is met, what blocks a merge, when a POA&M item is due. The model only rewords, and code rejects a draft that drifts from the facts.
- Honest limits: readiness is not authorization, a missing field counts as a failure, and the model never answers whether a system is authorized.

## Technical details

- Python 3.11, FastAPI, one static page, no database; runs live in memory (bounded) and the container is stateless.
- `library.py`: 15 declarative checks (AWS service, resource type, field, operator, severity, NIST 800-53 controls, rule name, owner) and three synthetic snapshots. `engine.py`: evaluation (a missing field fails), control status, POA&M generation, the gate, readiness, SSP text and the fixture self-test. `draft.py`: the prompt and verifier. `gateway.py`: one call to the shared LLM gateway (`LLM_GATEWAY_URL`) that reports the tier and model that answered; calls run as background jobs.
- API: `POST /api/run`, `GET /api/run/{id}/ssp`, `GET /api/run/{id}/poam.csv`, `POST /api/run/{id}/draft/{control}`, `GET /api/job/{id}`, `GET /api/selftest`, `GET /api/snapshots`, `GET /health`.
- Tests: `pytest -q`. Lint: `ruff check src tests`.
- Deploy: Dockerfile listens on `$PORT`, `/health` returns 200.
