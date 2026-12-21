# maritime-fleet-appsec-desk

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An application security desk for a distributed maritime fleet platform — vessel edge agents, a satellite uplink, cloud APIs, an operator console, a data pipeline and the pipeline that builds them. It maps the trust zones and data flows, threat-models each service into a risk register, reviews a new service design before build, reads the source and probes the running API (whitebox, greybox and blackbox), tunes the scanners that gate CI/CD, and ranks what is left by real-world risk with a deadline and a validated decision trail.

Everything runs against synthetic data: a fictional fleet platform, a bundled sample repository and an in-process API simulator. No socket is opened, nothing real is scanned, and every name, token and finding is invented. Code decides every verdict; a model may word a reviewer note from computed facts only, and the page says which source answered.

## Try this (about 3 minutes)

1. **Threat-model the fleet.** Press **1. Threat-model the fleet**. The architecture shows six trust zones (vessel edge, uplink DMZ, cloud services, operator access, data tier, build and supply chain) and eleven data flows. The service portfolio is ordered by open exposure: the satellite uplink gateway first, then fleet command, voyage planning and the rest. Click a service row to open its register: threats carry STRIDE, OWASP Top 10 / API Top 10, CWE, likelihood × impact, the fact read, the control, the owner and a due date by rating; download the register as CSV, **Show secure design pattern** writes the required controls and open items, and **Write reviewer note** produces a grounded summary.
2. **Review a new design.** Press **2. Review a new design**. The command relay v2 is held: no threat model, role-only authorization, command signatures without nonce or expiry, secrets in environment files, a plain audit log and incomplete CI scans. Each finding shows the design fact it read, the secure pattern and the question for the author. Switch to *Telemetry ingest v2* for ship-with-conditions and to *Voyage planning API: hardened rebuild* for a clean ship.
3. **Review the code and probe the API.** Press **3. Review the code and probe the API**. The whitebox pass lists ten findings with file:line, CWE/OWASP, CVSS score, the tainted path and a suggested fix, and lists the look-alikes it cleared (constant query, bound parameter, constant argv, authorized route, liveness route, local spool path). The assessment then generates an authorization matrix from the route table and runs greybox and blackbox probes through a scope guard and request budget: SQL injection, path traversal, SSRF, unsafe deserialization, cross-fleet reads and commands, command replay and an unauthenticated debug route are confirmed with a negative control each; four decoys are cleared. Findings seen from more than one method are marked *corroborated*. **Try an out-of-scope request** shows the guard refusing a metadata host, and **Press the kill switch** stops the next run.
4. **Tune the CI/CD gate.** Press **4. Tune the CI/CD gate**. The tuned pipeline runs four scanners over a labelled pull request: SAST with a custom CodeQL-style query pack, secret scanning with fleet patterns, SCA with index and dev-scope policy, and an authenticated DAST scan from the OpenAPI spec. Precision and recall are computed per tool against the answer key, the look-alikes cleared by tuning are listed with reasons, and the blocking gate holds the change. Press **Run baseline (all tuning off)** to see report-only mode, noisy false positives and missed findings. **Review the workflow** checks GitHub Actions files for `pull_request_target` with PR-head checkout, unpinned actions, write-all tokens, script injection and missing scans; paste your own workflow.
5. **Triage, decide and check the eval.** Press **5. Triage, decide and check the eval**. Findings from every source are merged, ranked by CVSS × exposure × service criticality, and given a deadline of 30, 90 or 180 days by severity. Try **close** with an empty evidence box (refused); **accept** a critical finding as the owning team (refused — it needs an approver outside the owning team and an expiry within 90 days). The eval table scores every detector against its answer key.

## What it shows

- **Threat modeling and design review as rules.** Nineteen threat rules and eighteen design checks read declared facts; every verdict (HOLD, SHIP WITH CONDITIONS, SHIP), rating, score and due date is computed and testable.
- **Whitebox with a small taint analysis.** AST rules track request-derived values inside each function and report SQL concatenation, path joins, SSRF, shell command construction and deserialization at the sink line; configuration flaws (disabled JWT verification, disabled TLS verification, a committed signing key, an Authorization header in a log) are separate rules; look-alikes are cleared with a reason.
- **Greybox and blackbox in one loop.** Authorization tests are generated from the route table and a fleet-ownership policy, and blackbox probes are paired with negative controls; the verifier reports a finding only when the probe shows the weakness and its control behaves as expected. A scope guard (host, method, route allowlist, request budget, kill switch) sits below the probes.
- **CI/CD tooling tuned against ground truth.** Scanner results are a labelled model of one change: tuning steps add a custom query pack, a secret pattern, SCA policy, an authenticated DAST scan and a blocking gate; precision/recall per tool and the gate verdict are computed from the model, and workflow review is a small set of YAML rules.
- **Risk-ranked remediation.** Priority combines CVSS, internet exposure and service criticality; the register assigns a deadline by severity and validates accept/close decisions (evidence to close, an outside approver and expiry to accept).
- **The model only writes notes.** Reviewer notes are checked: a reply is dropped when it states a figure the code did not compute. Scores, ratings, verdicts and decisions always come from code.

## Run locally

```bash
cd projects/maritime-fleet-appsec-desk
uv venv --python 3.11 .venv && uv pip install -e ".[dev]" --python .venv/bin/python
./run.sh serve      # http://127.0.0.1:8088
./run.sh test
./run.sh eval       # offline, prints the eval table, exit code is the gate
```

Set `LLM_GATEWAY_URL` to use model-written reviewer notes; without it the same places use rules-written notes and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, pydantic, one static page, no database, no build step. Container: non-root, serves on `$PORT`, `GET /health`, 128 MB.
- `data.py`: seven services in six trust zones, eleven flows, nineteen threat rules (STRIDE, OWASP Top 10 / API Top 10, CWE, likelihood × impact), three design briefs, remediation deadlines by rating.
- `threatmodel.py`: register per service, portfolio order by open exposure, CSV export, secure design pattern document.
- `design.py`: eighteen checks over declared design facts; verdict HOLD on any critical or three high findings, otherwise SHIP WITH CONDITIONS or SHIP; three samples.
- `codereview.py`: AST based whitebox review with intraprocedural taint tracking over the bundled sample repository; ten rules, CVSS 3.1 base scoring, suggested fixes, six cleared look-alikes.
- `target.py`, `guard.py`, `assess.py`: in-process API simulator with eleven routes, scope guard and request budget, generated greybox authorization matrix, blackbox probes with negative controls, merged findings across whitebox, greybox and blackbox, decoy clearing.
- `cicd.py`: labelled scanner model (SAST, secret scanning, SCA, DAST) with ten tuning steps, precision/recall per tool and overall, gate verdict, and a GitHub Actions workflow reviewer with baseline and hardened samples.
- `triage.py`: merged remediation register, priority, deadlines, decision validation and roll-up; `explain.py`, `llm.py`: shared free gateway client with number validation and tier labels.
- `evaluate.py`: offline eval over the answer keys with a gate on precision and recall, decoy clearing, workflow verdicts and design verdicts.
- API: `GET /health`, `GET /api/architecture`, `GET /api/register/{id}`, `/api/register/{id}/csv`, `/api/pattern/{id}`, `POST /api/register/{id}/note`, `GET /api/design/samples`, `POST /api/design`, `/api/design/note`, `POST /api/code/review`, `/api/assess`, `/api/assess/kill`, `/api/assess/reset`, `/api/assess/scope`, `GET /api/cicd/knobs`, `POST /api/cicd/scan`, `GET /api/workflow/samples`, `POST /api/workflow/review`, `GET /api/triage`, `/api/triage/csv`, `POST /api/triage/decide`, `/api/triage/rollup`, `/api/triage/note`, `GET /api/eval`.
- Limits: the code review reads four bundled files, the API simulator opens no socket, the scanner model is a labelled fixture rather than a real scanner run, and the workflow reviewer reads text patterns rather than a parsed YAML graph. The detectors and answer keys were written together, so the eval is a regression guard, not a benchmark.
- Tests: `tests/` (threat model counts and ordering, design checks and verdicts, each whitebox rule on its own mutation, taint propagation, target routes, guards and kill switch, probe verification and decoys, scanner tuning per knob, workflow rules, triage decisions and roll-up, API round trips, model text validation and tier labels). CI: `projects-ci`.
