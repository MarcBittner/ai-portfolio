# device-trust-gate-desk

A device-trust gate for single sign-on, with the remediation desk behind it. Each sign-in is decided from the state of the laptop it comes from, as reported by the device manager (Jamf on Mac, Intune on Windows): allow, ask for a stronger second step, or block. A scan finds every device that fails a posture check, a second pass drops the false alarms, and each real problem becomes a ticket with the exact device-manager action, a deadline and a control id. A named approver signs the fix off, the sign-in decision for that person flips from block to allow, and everything lands in a hash-chained audit log that exports as an evidence bundle.

The company is fictional and bundled in the app: 16 laptops, 16 people, 6 apps in three tiers (three of them in audit scope). It runs in process: nothing real is read or changed.

**Live:** https://device-trust-gate-desk.demo.tanglement.ai (synthetic data only; model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. Press **1. Scan the fleet**. The scanner raises 14 problems. The second pass drops three: a laptop that has been silent for 38 days because its owner is on approved leave (two findings), and a loaner whose missing EDR sensor has a valid, unexpired exception. A fourth look-alike stays: an exception that expired on 20 November. Eight tickets open.
2. Press **2. Check a sign-in**. Omar Haddad opening the ledger-close app is blocked: his macOS is below the minimum. The page lists each failing check and a plain-English explanation.
3. Press **3. Fix his laptop**. The model drafts the note to Omar, code checks it, the IT admin approves with a change record, and Omar's decision for the ledger changes. Try approving as Omar himself through the API: refused.
4. Press **4. Simulate turning enforcement on**. See who would be blocked or asked for a step-up before anything is switched, with the audit-scope blocks called out. Switching needs the IT manager and a change record.
5. Press **5. Intune webhook**. A compliance event for one device opens a ticket once, never twice; for a device the verifier finds fine, it opens nothing.
6. Open **Okta policy as Terraform** and the **evidence bundle**. Read the eval table: with the second pass precision is 1.0, without it 0.786.

## What it shows

- **The sign-in decision is code.** Six checks (enrolment, disk encryption, EDR sensor, OS version, patch age, device-manager check-in), each ok, soft or hard; each app tier requires a different subset; the worst failing check sets allow, step-up or block.
- **Look-alikes are rejected for a stated reason.** A threshold scanner flags leave and exceptions as problems; the verifier checks the leave record and the exceptions register and says why it drops each.
- **The model writes words, code checks them.** The note to the user may not mention a check that did not fail, and may not carry numbers or links. A rejected reply falls back to a template and the page says so.
- **Changes need a human and a record.** The device owner cannot approve their own fix, audit-scope tickets need a change reference, only the IT manager can turn enforcement on, and each step is in the audit chain.
- **Policy as code.** The same thresholds render as Okta device-assurance and sign-on policy Terraform.

## Run locally

```bash
cd projects/device-trust-gate-desk
./run.sh setup
./run.sh eval        # offline, prints the eval table, exit code is the gate
./run.sh serve       # http://127.0.0.1:8071
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for model-written text; without it the same places use templates and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, no GPU, no database, 256 MB; state is in memory, one tenant per `x-session` header (50 kept).
- **Checks (`checks.py`):** managed, encryption, edr (stale after 3 days is soft), os (macOS 14.6, Windows build 22631), patch (soft over 30 days, hard over 60), checkin (soft over 7, hard over 30). Tier 1 requires all six, tier 2 the first four, tier 3 enrolment and encryption. A valid exception waives its check for the gate; leave does not, because a signed-in device is not on leave.
- **Verifier:** leave excuses only `patch` and `checkin`; an exception excuses its own check until its date; an expired exception is reported with that fact.
- **Tickets (`remediate.py`):** one per device, priority P1 (hard failure and the owner holds a tier 1 app, 3-day SLA), P2 (7 days), P3 (14 days); the action is Jamf or Intune specific; every item carries an ITGC control id.
- **Gate (`gate.py`):** approver list, no self-approval, change reference for audit-scope tickets, before and after decisions stored on the ticket, SHA-256 chained audit log, evidence bundle with a digest over all of it. Enforcement is an audit/enforce switch with a simulation of every user and app pair.
- **Webhook:** `POST /api/webhooks/intune {device, state}` is idempotent per device.
- **Terraform:** `GET /api/policy.tf` renders `okta_policy_device_assurance_macos`, `okta_policy_device_assurance_windows` and two `okta_app_signon_policy_rule` resources. It is generated text; it is not applied or run through `terraform validate` here.
- **Eval (`evaluate.py`, `truth.py`):** the expected findings and 15 sign-in decisions are written by hand in `truth.py`, which the core modules never import. Gate: precision 1.0, recall 1.0, no look-alike reported, 15 of 15 decisions, every template note valid, self-approval refused, audit chain verifies.
- **Honest labels:** the gateway reports the tier that answered; `fallback` and `offline` are shown next to the text.
- **Tests:** `tests/` covers each check, each labelled sign-in, the verifier, tickets and SLAs, the note validator including a rejected model reply, the approval refusals, enforcement, the webhook, the tamper check on the audit chain and the API.
