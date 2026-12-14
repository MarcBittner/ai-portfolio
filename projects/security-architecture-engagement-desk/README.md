# Security architecture engagement desk

A security architect's first weeks on a client engagement, on synthetic data. It ranks a portfolio of six applications by open risk, threat-models one of them, keeps a risk register with the mitigating control and its framework references, reviews a GitHub Actions workflow, writes the secure design pattern document, drafts a penetration-test scope, and turns the register into a leadership status update.

Live demo: https://security-architecture-engagement-desk.demo.tanglement.ai

Everything is synthetic: six fictional applications (a customer portal, a claims mobile app, a partner API, an internal reporting workbench, a payments batch pipeline and a marketing microsite) hosted on three clouds.

## Try it (about 3 minutes)

1. **Portfolio.** Six applications in assessment order. The partner API comes first (internet-facing, static keys, webhooks the server calls), then the customer portal and the payments batch pipeline. The marketing microsite is last and has no gaps.
2. Click **Customer portal**. The **Register** lists the threats its shape triggers, each with STRIDE category, OWASP Top 10 reference, likelihood × impact, the control that mitigates it, and the NIST SP 800-53, CIS v8, CSA CCM and ISO 27001 references for that control. Download it as CSV.
3. On a Critical row (for example users reaching other users' records) press **Close with evidence** with an empty box: refused. Type "object checks and tests in release 9" and close it. Try **Accept risk** on a High row with no approver: refused. Name the owning team as approver: refused. Name someone else: accepted.
4. **Pipeline.** Load the risky workflow and press **Review pipeline**: a pull-request-target checkout of untrusted code, untrusted text in a shell script, an unpinned third-party action, a piped install script, long-lived cloud keys, no permissions block and no scanning step. Load the hardened workflow and it passes.
5. **Pattern & test scope.** Pick the payments batch pipeline: the pattern document lists required controls, how each is proven, and what is open before release. Draft the penetration-test scope.
6. **Leadership status.** The update recomputes from your decisions: Red / Amber / Green, open gaps by rating, exposure score before and after, the next three actions with owners and due dates.

## Why it is built this way

- **Code decides.** Which threats apply, scores, ratings, due dates, workflow findings and the status roll-up are plain tested rules. There is no model call in this demo, so every number can be traced to a line of code.
- **A register, not a report.** Each risk has an owner, a due date by rating, a proof of control, and a decision trail. Closing needs evidence; accepting a High or Critical risk needs an approver outside the owning team; accepted risks still count in the exposure score.
- **Frameworks as columns, not as the product.** The mapping from control to NIST, CIS, CSA CCM and ISO references is data in one file, so a client's own framework can replace it.
- **Pipeline review is part of design.** The same findings that block a build map to the OWASP Top 10 CI/CD risks, so the design conversation and the pipeline check agree.

What it does not do: assess a real application, scan a cloud account, or replace a reviewer. Rules match the declared shape of an application, the framework references are a starter mapping and not an audit result, and the workflow review is static (it reads the YAML, it does not run it). Six applications and one workflow show the method.

## Run it

```
pip install -e ".[dev]"
uvicorn sead.api:app --port 8080   # http://localhost:8080
pytest -q
```

## Technical details

- FastAPI, one static page, PyYAML for the workflow review. No database; decisions live in the browser and are posted to `/api/status` for validation and roll-up.
- `catalogue.py` holds controls with framework references, the fourteen threat rules and the six applications. `engine.py` builds the register, portfolio order, decision validation, status, pattern document and test scope. `pipeline.py` reviews workflows.
- Endpoints: `GET /api/portfolio`, `/api/register/{app}`, `/api/register-csv/{app}`, `/api/pattern/{app}`, `/api/pentest/{app}`, `POST /api/pipeline`, `POST /api/status`, `GET /health`.
- Container: python:3.11-slim, non-root, listens on `$PORT`, 256 MB.
