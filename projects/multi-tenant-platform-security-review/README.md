# multi-tenant-platform-security-review

A security agent that reviews a simulated multi-tenant cloud platform the way a platform-security engineer would on a first week: it tests the walls between tenants, looks for exposed secrets, checks images, CI and hosts, tests whether the detection rules would fire, and writes a threat model from the service inventory. Every finding comes with evidence you can replay and a fix written as Kubernetes YAML, SQL or Terraform.

Everything runs against an in-process simulation of a control plane. No socket is opened, so nothing real can be scanned, and every name and value is made up.

**Live:** https://multi-tenant-platform-security-review.demo.tanglement.ai (the model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. Open the page and press **Run the platform review**. The trace streams the plan and every tool call. Findings appear as the verifier confirms them; three look weak but get rejected, each with a stated reason.
2. Click a finding: evidence, why it got that severity, a `curl` line that replays the check, and a proposed fix. **Explain with the model** asks the shared LLM gateway; the answer is labelled with the tier that wrote it.
3. Read the **threat model** below: threats generated from the service inventory by fixed rules, each linked to the findings that confirm it. **Narrate with the model** writes two sentences; any number the code did not compute is thrown away.
4. Press **Try an out-of-scope request**: a probe of another cluster and of the key store are refused by the guard; a normal read goes through.
5. Press **Press the kill switch mid-scan**: the run stops and every later tool call is refused.
6. Read the eval table at the bottom: precision and recall against the seeded ground truth, with and without the verifier. Tick "skip the verifier" and run again to see the three decoys reported as real weaknesses.

## What it shows

- Twelve seeded weaknesses across the areas a platform team owns: privileged tenant pods, missing network isolation, over-broad RBAC, plaintext secrets, a vulnerable base image past its patch deadline, an unsigned mutable image, CI that hands secrets to fork code, a role that can step up to fleet admin, a stale signing key, an unpatched node pool, a table without row-level security, and a detection gap.
- Three decoys that fool a cheap check: a privileged pod under an approved and expiring exception, an old certificate that rotates itself, a critical advisory a VEX statement marks as not affected.
- Tenant boundary tests are real probes against the simulation: a connection from one tenant into another, a query as one tenant that returns another's rows, an RBAC "can-i" for a tenant CI account. Each is paired with a control that must come out the other way.
- A guard that does not rely on the model: cluster scope, excluded paths, method, request budget and kill switch are checked in `guard.py` on every call.
- Findings, severities and fixes come from code. The model only phrases summaries and explanations.

## Run locally

```bash
cd projects/multi-tenant-platform-security-review
./run.sh setup
./run.sh eval        # offline, prints the eval table, exit code is the gate
./run.sh serve       # http://127.0.0.1:8031
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway to get model-written text; without it the same places use deterministic templates and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, in-memory SQLite blackboard, static single-page UI. One container, `$PORT`, `GET /health`, no GPU, no external database. The agent loop is plain Python (planner, workers, verifier over a blackboard); the blackboard is two tables and moves to Postgres by swapping the connection. Fixes are emitted as Kubernetes YAML, Kyverno policy, Postgres RLS and Terraform.
- **Flow:** `discover` reads the control-plane index and `/inventory`; `plan` routes each area to a worker and orders tasks by class severity; workers send bounded requests through `Run.call`, which asks the guard first.
- **Workers:** workload, network, rbac, secrets, vuln, supplychain, ci, iam, rotation, host, isolation, detection. Each uses a cheap detector (a privileged flag, an old creation date, a critical advisory) to post a candidate.
- **Verifier:** a second request plus a negative control per class. Privileged pods need no active exception; network and database findings need the probe to succeed where the control is refused; vulnerabilities need the package installed below the fixed version, no VEX not-affected statement and a missed deadline; rotation needs a stale last-rotation date and no automation; detection replays an event and requires a control event to alert.
- **Threat model:** `threatmodel.py` applies six STRIDE-tagged rules to each inventory service and links every threat to verified findings of the classes it names. Narration is validated against the computed counts.
- **Guard:** authorised cluster list, excluded path prefix (`/vault/kms`), method allow-list, 150-request budget, kill event. Blocked calls emit a `blocked` event; the planner proposes the out-of-scope leads it finds so the refusal is visible.
- **Eval:** `evaluate.py` scores a run against `GROUND_TRUTH` by (class, path). The agent module never imports the ground truth (a test asserts it). Gate: precision >= 0.95, recall >= 0.90, zero decoys. Offline result: verifier on 12/12 found, precision 1.000; verifier off 15 reported, precision 0.800.
- **Secrets:** evidence redacts literal secret values; a test asserts the seeded value never appears in a finding.
- **Honest labels:** the gateway returns the tier that answered; `fallback` and `offline` answers are labelled in the UI.
- **Endpoints:** `POST /api/runs`, `GET /api/runs/{id}?after=n`, `POST /api/runs/{id}/kill`, `POST /api/runs/{id}/summary`, `GET /api/runs/{id}/threatmodel`, `POST /api/runs/{id}/threatmodel/narrate`, `POST /api/runs/{id}/findings/{fid}/explain`, `POST /api/probe`, `GET /api/eval`, `GET|POST /target/...` (the simulated control plane, for replaying checks).
- **Tests:** precision and recall against the ground truth, decoy rejection, replay of every finding's check, the scope guard, budget, kill switch, number validation of model text, secret redaction, tenant-boundary probes, and the API.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
