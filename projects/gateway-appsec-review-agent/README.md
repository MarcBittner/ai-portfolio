# gateway-appsec-review-agent

A security review agent for a Python LLM-gateway codebase. It reads the source, generates authorization tests from the route table, fuzzes the API, probes for prompt injection, checks the Dockerfile, the release workflow and the dependency file, then ranks what it proved by CVSS and writes a report with a proof-of-concept request for each finding. Every finding is re-tested by a second method with a negative control before it is reported.

The target is a small gateway bundled in this repo (`sample_gw/`) with 12 seeded issues and 3 decoys that look vulnerable but are not. It runs in process: nothing real is scanned.

![The review finished: 12 findings ranked by CVSS, one opened](docs/screenshot.png)

**Live:** https://gateway-appsec-review-agent.demo.tanglement.ai (synthetic data only; model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. Open the page and press **Review the gateway**. The trace streams the plan, every file read and request, each candidate and each verdict. Findings appear ranked by CVSS.
2. Click a finding. You get the evidence line, the CVSS vector, a `curl` proof of concept you can replay against the bundled gateway, and a diff-style fix. **Explain with the model** asks the shared LLM gateway and labels the tier that answered.
3. Open **Generated authz tests (pytest)**: the matrix the agent built from the route table and the owner's policy, and ran.
4. Press **Try an out-of-scope request**: another host, an excluded path and a file outside the repo are all refused by the guard.
5. Press **Press the kill switch mid-review**: the run stops and every later tool call is refused.
6. Read the eval table. Tick "skip the verifier" and review again to see the three decoys reported as vulnerabilities.

## What it shows

- **Static and dynamic review in one loop.** AST rules find a default master key, SQL built from request input, `pickle.loads` on a request field, a JWT `alg: none` branch and a logged `Authorization` header. A generated authorization matrix, a bounded fuzzer and prompt-injection probes find the same classes from the outside. Where both see the same issue the finding records both ("corroborated").
- **LLM-specific attack surface.** A document containing `TOOL: read_secret {...}` makes the simulated upstream model request a tool the gateway then runs with no per-key allowlist (excessive agency, prompt injection).
- **Supply chain and CI.** A release workflow that checks out a pull request under `pull_request_target`, a root container image that pipes a remote script into a shell, and an internal package pulled through `--extra-index-url` without a pin.
- **Decoys are rejected for a stated reason.** A `subprocess` call with a constant argument list, an f-string SQL that only interpolates a module constant, and a public model list by design. A keyword scanner reports all three; the verifier rejects them (constant argv, no tainted input, no tenant data in the body).
- **Scores come from code.** Severity is computed from the CVSS 3.1 vector (`cvss.py`, tested against published scores). The model only phrases the summary and the per-finding explanation, and a summary that quotes a number code did not compute is thrown away.
- **A trust gate below the model.** Host allow-list, excluded paths, method list, a file-read root, a 200-request budget and a kill switch are checked in `guard.py` on every call. The planner deliberately proposes three out-of-scope leads so the refusals are visible.

## Run locally

```bash
cd projects/gateway-appsec-review-agent
./run.sh setup
./run.sh eval        # offline, prints the eval table, exit code is the gate
./run.sh serve       # http://127.0.0.1:8031
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for model-written text; without it the same places use deterministic templates and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite (in memory) for the blackboard and the sample gateway's store, one static page. One container, `$PORT`, `GET /health`, no GPU, no external database, 256 MB.
- **Target:** `sample_gw/` is real Python that the agent reads as text and calls as a handler (`SampleGateway.handle`). The SSRF "network" is a dictionary, the upstream model is a function that obeys `TOOL:` lines, and the pickle route is analysed statically rather than fed a payload.
- **Workers:** `sast` (AST detectors), `config` (workflow, Dockerfile, requirements), `authz` (matrix from `policy.py`, rendered as pytest by `authzgen.py`), `authn` (default keys, forged JWT), `fuzz` (mutated `model`, `team_id`, `image_url`), `llm` (injection), `logs`. Candidates are keyed by (class, location) so two workers finding one issue merge.
- **Verifier:** per class, a different payload and a control. SQL injection needs a UNION to read the keys table while an always-false clause returns nothing; SSRF needs metadata credentials for a link-local URL and image bytes for a public one; JWT needs the unsigned token accepted and a wrongly signed one rejected; static findings are re-derived from the AST (`sql_is_tainted`, `subprocess_is_dynamic`, `reaches_request_input`). A SQL lead from the static rule is promoted to "SQL injection" only once taint is shown.
- **Eval:** `evaluate.py` scores a run against `truth.py` by (class, location); the agent modules never import it (a test asserts that). Gate: precision >= 0.95, recall >= 0.90, no decoy reported. Offline result: all workers with verifier 12/12 found, precision 1.000; without the verifier 15 reported, precision 0.800; static workers only recall 0.667; dynamic workers only recall 0.667.
- **Honest labels:** the gateway returns the tier that answered; `fallback` and `offline` answers are labelled in the UI.
- **Endpoints:** `POST /api/runs`, `GET /api/runs/{id}?after=n`, `POST /api/runs/{id}/kill`, `POST /api/runs/{id}/summary`, `GET /api/runs/{id}/report.md`, `GET /api/runs/{id}/authz-tests.py`, `POST /api/runs/{id}/findings/{fid}/explain`, `POST /api/probe`, `GET /api/eval`, `GET|POST /target/...` (the bundled gateway, for replaying proofs of concept).
- **Tests:** `tests/` covers CVSS scores, the eval gate and its ablations, decoy rejection with reasons, evidence replay, the guard (scope, traversal, budget), the kill switch before and mid-run, number validation of model text, the gateway client tiers, the AST helpers and the API.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
