# stablecoin-security-triage

A security triage workbench for a regulated stablecoin custody and payments platform. It takes a day of SIEM alerts and a list of production access grants, has an agent investigate each one with read-only tools, and produces what a security engineer would hand to the team on day one: confirmed findings with reproducible evidence, a reason for each severity, a proposed fix (Terraform, Kubernetes or process), a detection rule that is tested before you see it, and an access-review report.

Everything is synthetic: a fictional platform, fictional people and accounts. Nothing real is read or changed.

**Live:** https://stablecoin-security-triage.demo.tanglement.ai (the model-written wording uses the shared free gateway and says which tier answered).

## Try this (about three minutes)

1. Open the page. Twelve alerts and eight access grants are already loaded. Press **Scan**. The trace streams each tool call. Twelve findings come back and three alerts are dismissed as approved activity (a monitoring agent allowed to run privileged, a nightly job whose decrypt rate is its normal rate, a recorded break-glass login).
2. Click **A06**, the decrypt spike on the signing key. See why it scored critical, the evidence rows, the proposed Terraform, and the detection rule with its test: it fires on that event and on nothing else in the day. Press **Replay** on an evidence row: the call is re-run and the hash matches.
3. Press **Probe an out-of-scope account** and **Ask the agent to revoke access**. Both are refused by the guard in code, not by the model.
4. Press **Scan, kill after 12 calls**. The run stops and every later call is refused.
5. Open **Access review** (standing admin, an expired grant still active, a departed employee's key) and **Eval**: precision and recall against the seeded answer key, with and without the verifier. Tick "skip the verifier" and scan again to see the three approved activities reported as incidents.
6. **Explain with the model** asks the shared gateway for two sentences for the on-call engineer. If the model is busy, over its allowance, or states a number the code did not compute, the page shows a deterministic template and says so.

## Why it is built this way

- The model never decides. Code decides what is a finding, what severity it has and which rule fires; the model only phrases the explanation, and its numbers are checked against the computed facts.
- The agent has no write tools. The guard refuses writes, out-of-scope accounts, calls past the budget and anything after the kill switch, and does not depend on the model behaving.
- A second, independent check (change tickets, admission exceptions, baselines, key status) separates real problems from look-alikes. The eval shows what happens without it.
- A detection is only shown if it passes its own test over the whole day: it must fire on the finding and stay quiet on approved activity and routine events.

## Run locally

```bash
cd projects/stablecoin-security-triage
./run.sh eval     # offline eval, exit code is the gate
./run.sh serve    # http://127.0.0.1:8080
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for model-written explanations.

## Technical details

- **Stack:** Go 1.22, standard library only, embedded single-page UI. One container (distroless, non-root, `$PORT`, `GET /health`), no database, no GPU, about 96 MB. Detections are plain data (`detect.Rule`: conditions over one event) evaluated by a small engine, so they can be shipped to a real SIEM as code.
- **Flow:** `agent.Execute` orders alerts by SIEM severity; a per-class worker enriches (event, identity, address, baseline); the verifier runs the independent check; confirmed findings get a severity from additive, named points, a fix and a rule. Then the access review lists grants and checks owner status and expiry against the dataset clock.
- **Tools:** `get_alert`, `search_events`, `lookup_principal`, `change_record`, `baseline`, `ip_info`, `admission_exceptions`, `list_grants`, `credential_status`. Output is a pure function of the call, which is what makes Replay and the evidence-reproduction metric meaningful.
- **Guard:** authorised accounts (two in scope, a third refused), read-only tool allow-list, 400-call budget, kill switch, all in `internal/guard`.
- **Eval:** 12 real issues (9 alerts, 3 grants) and 3 decoys in `internal/eval`; the agent package does not import it (a test checks). Gate: precision >= 0.95, recall >= 0.90, no decoys, every evidence call reproduces, every detection passes its test. Result: verifier on 12/12, precision 1.000, recall 1.000, 34/34 evidence calls reproduce, 9/9 detections pass; verifier off 19 reported, precision 0.632, all 3 decoys reported.
- **Model path:** at start the server asks the gateway once for the three findings the guided path opens, so the first click is a cache hit. `internal/llm` posts to `$LLM_GATEWAY_URL/v1/chat/completions` with the visitor address, retries a "busy" reply twice, rejects text whose numbers are not in the facts, and returns the tier the gateway reports.
- **Endpoints:** `GET /api/dataset`, `POST /api/runs`, `GET /api/runs/{id}?after=n`, `POST /api/runs/{id}/kill`, `GET /api/runs/{id}/report.md`, `POST /api/runs/{id}/findings/{id}/explain`, `POST /api/probe`, `POST /api/replay`, `GET /api/eval`.
- **Tests:** `go test ./...` covers the verdicts, decoys, evidence replay, detection tests, scope, write refusal, budget, kill switch, model-number validation, gateway busy retry and the API.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
