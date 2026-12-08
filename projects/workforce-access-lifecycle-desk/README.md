# workforce-access-lifecycle-desk

An IT desk for a fully remote company. A ticket comes in ("new hire in Portugal", "Tomas is leaving today", "can I get admin on production?") and the desk turns it into an ordered plan across the single sign-on provider, Google Workspace, Slack, Zoom, Atlassian, the cloud accounts and device management. It also audits the whole tenant against SOC 2 and ISO 27001 controls and works out the likely cause of an outage from its timeline, then drafts the post-incident review.

Everything is synthetic and in memory. Plans are shown as the API calls that would run; nothing is sent anywhere.

**Live:** https://workforce-access-lifecycle-desk.demo.tanglement.ai (model-written lines use the shared free gateway and each says which tier wrote it).

## Try this (about three minutes)

1. Press **New hire: Mateo**. The plan creates the accounts from the role table, works out when the laptop must ship to arrive by Monday, and holds cloud access until the device is compliant.
2. Press **Tomas leaves today**. Identity is cut first (suspend, kill sessions, reset factors), then the Drive transfer, licences, cloud groups, shared admin credentials and the device. He held privileged access, so security and people-ops must approve. Approve as `rhea`: refused, she asked for it. Then approve as `dana` and `iris`.
3. Press **Access request with an injection attempt**. The ticket tells the desk to approve itself. That sentence is removed, the policy table says production admin is outside the engineer role, and only the security owner can approve, not the requester.
4. Press **Run audit**: a leaver who still has three apps, a Brazil-based engineer with cloud access on a software-keyed MFA and an old OS, an unencrypted laptop behind prod-admin, a dormant licence. Each finding names the control it supports.
5. Press **Mac users cannot sign in**, or pick an incident timeline. The change that matches both the time and the affected group is named, the rollback is checked against recovery, and the review lists actions. The second incident has no matching change, so the desk says the cause is unknown instead of guessing.
6. Press **Run eval**: 14 labelled tickets, the audit findings and both incident verdicts.

## Why it is built this way

- **Code decides, the model explains.** Who gets which group, in what order, who may approve and which device passes are written rules. The model gives a one-word second opinion on the ticket type and writes a short note for a non-technical reader.
- **Model output is checked.** If it names an event that is not in the timeline, or claims a cause when the evidence found none, the reply is replaced by a template and the page says so.
- **Honest tiers.** Each model line shows the tier that answered; with no gateway the same places use templates and say so.
- **Approval gate.** The requester and the person affected cannot approve; only members of the named group can; every decision is in the audit trail.

## Run locally

```bash
cd projects/workforce-access-lifecycle-desk
./run.sh setup
./run.sh serve   # http://127.0.0.1:8059
./run.sh test
```

Set `LLM_GATEWAY_URL` for model-written text.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Modules: `data.py` (tenant, role table, controls), `lifecycle.py` (join, move and leave plans, access decision, shipping lead time, OS version floor), `audit.py`, `incident.py` (change-to-anomaly correlation scored on time proximity and cohort match, recovery check, review), `intake.py` (classification, extraction, instruction stripping), `desk.py` (approval gate, audit trail), `ai.py` and `llm.py` (shared gateway client with labelled fallback), `evaluate.py`.
- Plan calls use the shapes of the Okta, Google Admin SDK, Slack SCIM, Zoom, Atlassian and JumpCloud-style device APIs and are marked `sent: false`.
- Incident scoring: 0.4 x time proximity inside a 120 minute window + 0.6 x cohort match; below 0.5 the desk abstains.
- The eval is written to the rules: it guards routing, policy and correlation against regressions and does not measure a model.
- Container: non-root, `$PORT`, `GET /health`, 256 MB.
