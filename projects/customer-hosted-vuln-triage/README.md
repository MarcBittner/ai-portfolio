# customer-hosted-vuln-triage

![Vulnerability triage by real-world risk](docs/screenshot.png)

A DevSecOps engineer receives findings from SAST, SCA, secrets and container scans on every build, and the score alone does not say what to fix first. This page ranks each finding by what matters in practice: is it exploited in the wild, is it reachable from our code, and where does the software run (our AWS account, or a customer-managed environment we cannot patch). A model proposes the priority and the fix deadline; code recomputes both and rejects a proposal that ranks by score alone. Opening tickets is simulated.

**Live:** https://customer-hosted-vuln-triage.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Six findings before a release.** Press "Run it": the exploited library flaw is P1 with a two-day deadline and a customer advisory, because it ships to customer-hosted installs. The unreachable 9.1 is only P3.
2. **Cloud-only release.** A reachable 7.2 is P2; a 3.7 header leak is P3.
3. **A flaw attackers are already using, with no patch.** The plan adds a compensating control and says to track the vendor fix.
4. **Nothing reachable and nothing severe.** The page declines to schedule anything.
5. **Bad proposals.** Five wrong triages (ranked by score, an exploited flaw downgraded, a wrong deadline, a committed key ignored, a finding skipped). Each is rejected with the reason.

## Why it is built this way

- A score ranks vulnerabilities in general; reachability and exploitation rank them for this product.
- Customer-hosted installs change the answer: a fix means a patched build and an advisory, not a deploy.
- Deadlines per priority give a resolution time that can be measured and reported.

## Run it locally

```bash
cd projects/customer-hosted-vuln-triage
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rule:** P1 (2 days) exploited and reachable; P2 (14) reachable and CVSS 7 or higher; P3 (60) reachable, or unreachable at CVSS 9 or higher; otherwise P4 (180).
- **Verifier:** every finding triaged; priority and deadline equal the recomputed values.
- **Scope:** findings are supplied; the demo does not run scanners.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
