# access-governance-agent

An access review agent for a company's people, service accounts and AI agents. It reads who holds what across five apps, checks the identity provider and the access logs, and finds access that is dormant, bigger than anyone uses, left behind by someone who quit, or owned by nobody. Each finding is re-checked with a second query before it is reported, gets a severity from a written rubric, and comes with a proposed fix. A human approves the fix, the change is simulated first, and everything lands in a hash-chained audit log that exports as an evidence bundle.

The tenant is fictional and bundled in the app: 28 grants across 5 apps, 12 seeded problems and 3 look-alikes that are fine. It runs in process: nothing real is read or changed.

![A review finished: 12 findings, the critical one open with its evidence and a proposed revocation](docs/screenshot.png)

**Live:** https://access-governance-agent.demo.tanglement.ai (synthetic data only; model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. Open the page and press **1. Run the access review**. The trace streams every tool call (grants, identity records, log queries), each candidate and each verdict. Three candidates are rejected with a reason: a break-glass admin that is unused by design, an admin on approved leave, and a backup role that really does use all four of its powers.
2. Click a finding. You get the evidence (the exact tool call and a digest that replays to the same result), the severity and why, the proposed change with a 30-day impact simulation, and the reviewer it is assigned to. **Explain with the model** asks the shared LLM gateway.
3. Press **2. Approve the top finding**. The terminated engineer's org-owner grant is revoked as the assigned reviewer. The campaign bar moves and the audit log gains an `approve` and an `apply` entry. Open an AI-agent finding instead and you must acknowledge that a live workload would lose calls before the gate accepts the approval.
4. Open **Evidence bundle (JSON)** or **Evidence report (markdown)**: findings, evidence, decisions, the audit chain and a sha256 over all of it.
5. Press **3. Try an out-of-scope request**: an app outside the review, another tenant and a direct revoke are all refused by the guard.
6. Press **4. Kill switch mid-review**: the run stops and every later tool call is refused.
7. Read the eval table. Tick "skip the verifier" and run again to see the three look-alikes reported as problems.

## What it shows

- **The same review for people and for AI agents.** Agent tokens are treated as identities with owners: one belongs to a person who left 33 days ago, one never expires, one is a review bot holding `admin:org` and `delete_repo` that only reads, one has `shell.exec`, `fs.write` and open fetch granted and never calls them.
- **Code decides, the model phrases.** Detectors, the verifier, severity and the proposals are plain code. The model only writes the explanation and the summary, and the page says which tier answered.
- **Look-alikes are rejected for a stated reason.** A threshold scanner flags all three; the verifier checks the exceptions register and the usage log.
- **No write tool.** The agent can call four read-only tools. Changes exist only as proposals that a named reviewer approves, never a person on their own access, with an impact simulation and an acknowledgement when a live workload would be hit.
- **Evidence an auditor can check.** Every evidence line stores the tool call and a digest; the bundle replays each call on a fresh tenant and the audit chain verifies end to end.

## Run locally

```bash
cd projects/access-governance-agent
./run.sh setup
./run.sh eval        # offline, prints the eval table, exit code is the gate
./run.sh serve       # http://127.0.0.1:8057
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for model-written text; without it the same places use deterministic templates and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, no GPU, no external database, 256 MB; state is in memory.
- **Tenant:** `directory.py` holds 23 identities (human, service, agent), 28 grants in scope plus one in an out-of-scope payroll app, and an access log per grant. "Last used" is derived from log events, never stored.
- **Tools and guard:** `tools.py` exposes `list_grants`, `idp_get`, `events` and `exceptions`. `guard.py` checks tenant, app allow-list, tool allow-list, a 400-call budget and the kill switch on every call, below the planner.
- **Detectors (coarse, post candidates):** terminated-but-active, dormant (60 days privileged / 150 read), excessive (4+ permissions at write or admin), orphaned non-human identity, token without expiry, risky MCP tools, one credential used from several networks, toxic pair (create and approve payment).
- **Verifier (different query per class):** dormant uses a 400-day log window, the break-glass drill record and the leave record, with 90/180-day limits; excessive recomputes used vs granted over 90 days (verified at 34% used or less); shared credential needs two people, not two networks; terminated-active counts events after the termination date and escalates to critical on live use.
- **Gate:** `gate.py` proposes, simulates (calls in the last 30 days that would be denied), applies to the in-memory tenant on approval, and appends to a SHA-256 chained audit log. `campaign.py` routes each item to the manager or active owner (the security lead for orphans), refuses the wrong reviewer, and builds the evidence bundle.
- **Eval:** `evaluate.py` scores a run against `truth.py` by (class, grant); the agent modules never import it (a test asserts that). Gate: precision 1.0, recall 1.0, no look-alike reported, every evidence digest replays, the three scope probes are blocked, a killed run reports nothing. Offline: with verifier 12/12 found, precision 1.000; without it 15 reported, precision 0.800.
- **Honest labels:** the gateway returns the tier that answered; `fallback` and `offline` are shown in the UI. Model text that is a heading or cut mid-sentence is cleaned in `llm.py`.
- **Endpoints:** `POST /api/runs`, `GET /api/runs/{id}?after=n`, `POST /api/runs/{id}/kill`, `POST /api/runs/{id}/decide/{fid}`, `GET /api/runs/{id}/evidence.json|md`, `POST /api/runs/{id}/findings/{fid}/explain`, `POST /api/runs/{id}/summary`, `POST /api/probe`, `GET /api/eval`.
- **Tests:** `tests/` covers every seeded finding and decoy, severity labels, evidence replay and tamper detection, the guard, the kill switch before and mid-run, the gate (reviewer, self-approval, acknowledgement, narrow, keep), the audit chain, the bundle, the gateway client tiers and the API.
