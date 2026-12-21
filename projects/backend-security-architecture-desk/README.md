# backend-security-architecture-desk

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security architect's desk for a digital-asset backend. It maps the trust zones and data flows of a fictional wallet and custody platform, threat-models each service into a risk register, reviews a new backend design before build, and rolls the decisions into a risk status for engineering. Code decides every verdict; a model can write the reviewer note from the computed facts only, and the page says which source answered.

Synthetic data: a fictional wallet and custody platform; no real chain, keys or funds.

## Try this (about 3 minutes)

1. **Architecture.** Six services are ranked by open exposure so the first review goes where it matters: the internet-facing withdrawal API first, then the deposit watcher (v2 still in design), the partner webhook dispatcher, the chain indexer, the analytics export, and the signing service. The trust-zone map follows a request from customer apps through the edge zone and mTLS service tier to the key zone (signing service, HSM/KMS) and the data zone (ledger, warehouse). Click a service row to open its register.
2. **Threat model & register.** For the withdrawal API the register lists fourteen triggered threats, most urgent first: signing without chain-id, nonce, amount-limit and dual-approval policy checks; a stolen bearer token with no second factor; an unpinned pipeline; account fields not protected at field level. Each row shows STRIDE, OWASP Top 10 reference, likelihood × impact, the mitigating control, its NIST 800-53, CIS v8, CSA CCM and ISO 27001 references, the proof and the due date. Download it as CSV. Click a Critical row and press **Close with evidence** with an empty box: refused. Type "policy tests in release 9" and close it. Press **Accept risk** on a High row with no approver: refused; name the owning team: refused; name someone outside it: accepted. **Design pattern document** writes the required controls and open items for the service. **Write reviewer note** asks for a short note from the facts.
3. **Design review.** Press *Withdrawal approvals v2: key and auth gaps*: HOLD. The signing key sits in an environment variable, authorization is role-only, the signing policy lacks chain-id and nonce checks, secrets come from the environment and there is no threat model. Every finding shows the fact it read, the secure pattern and the question for the author. Press *Deposit indexer v2: sound, one restore gap*: SHIP WITH CONDITIONS (no rehearsed restore). Press *Partner webhook dispatcher: after the fixes*: SHIP. **Write reviewer note** sends the computed facts to the shared gateway; a reply that invents a figure is rejected and the rules-written note is shown instead, with the source named.
4. **Risk status.** Press **Update risk status**: Red / Amber / Green, open gaps by rating, exposure before and after, the next three actions with owners and due dates, and any rejected decisions. Accepted risks still count in exposure.

## Why it is built this way

- **Architecture first, then the register.** Each threat is triggered by declared facts about the service (zone, data class, internet exposure, sign-in, database, signing role, outbound calls, build) and lands on one control with its framework references and a test that proves it. A reviewer can argue with a rule instead of a mood.
- **Backend and data security are specific.** Signing keys never leave HSM/KMS; withdrawals are checked for chain id, nonce, amount limits and dual approval; account fields are encrypted or tokenised at field level; database access is parameterised with a least-privilege role; secrets come from a vault as short-lived credentials; outbound calls, RPC endpoints and webhooks go through an allow-list and HMAC signatures.
- **A register, not a report.** Each risk has an owner, a due date by rating, a proof of control and a decision trail. Closing needs evidence; accepting a High or Critical risk needs an approver outside the owning team; accepted risks still count in exposure.
- **The model writes, code decides.** The design verdict and the risk register are plain tested rules. The model gets only the computed facts and its reply is dropped when it states a figure the facts do not contain. Without a gateway, a rules-written note is returned and labelled.
- **Frameworks as columns.** The control-to-reference mapping is data in one file, so a team's own framework can replace it.

What it does not do: assess a real system, scan a cloud account or replace a reviewer. Rules match the declared shape of a service and a design brief; the framework references are a starter mapping and not an audit result. Six services, three design briefs and one register show the method.

## Run locally

```bash
cd projects/backend-security-architecture-desk
./run.sh setup
./run.sh serve   # http://127.0.0.1:8078
./run.sh test
```

Set `LLM_GATEWAY_URL` to use model-written reviewer notes; without it everything runs on the rules-written notes.

## Technical details

- Python 3.11, FastAPI, pydantic, one static page, no database, no build step. Container: non-root, serves on `$PORT`, `GET /health`, 128 MB.
- `catalogue.py`: 19 controls with NIST 800-53, CIS v8, CSA CCM and ISO 27001 references, 18 STRIDE threats with OWASP Top 10 references, six services across five trust zones, ten data flows.
- `engine.py`: threat model (likelihood × impact, inherent/residual, due date by rating), portfolio order by open exposure, register and CSV, decision validation, risk status, design pattern document.
- `design.py`: 16 checks over a design fact set (threat model, caller auth, object authorization, key custody, signing policy, rotation, field protection, transport, database access, audit chain, secrets source, outbound allow-list, webhook signing, CI scans, restore test, log redaction); verdict HOLD on any critical or three high findings, otherwise SHIP WITH CONDITIONS or SHIP; three samples.
- `brief.py`, `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`, visitor id forwarded); a "busy" 429 is retried, hourly or daily limits are final; the reply is kept only if every figure of two or more digits in it occurs in the computed facts; labels say whether a hosted model, the shared CPU model, or a rules-written note answered.
- API: `GET /health`, `GET /api/architecture`, `GET /api/portfolio`, `GET /api/register/{service}`, `GET /api/register-csv/{service}`, `GET /api/pattern/{service}`, `POST /api/register/{service}/brief`, `POST /api/status`, `GET /api/design/samples`, `POST /api/design`, `POST /api/design/brief`.
- Tests: `tests/` (each design check on its own mutation, verdict thresholds, number validator, rejected and accepted model replies, tier labels, decision rules, status roll-up, API round trips). CI: `projects-ci`.
