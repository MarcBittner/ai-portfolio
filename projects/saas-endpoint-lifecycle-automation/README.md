# saas-endpoint-lifecycle-automation

New hire, transfer or departure: an IT team gets these as a sentence in a ticket. This demo reads that sentence and turns it into a plan across the identity provider, the collaboration apps, the mail system and the Mac and Windows device managers. Anything privileged waits for a human. The apply stops at the first failure and can be retried without doing anything twice. Every action goes into a tamper-evident audit log.

**Live:** https://saas-endpoint-lifecycle-automation.demo.tanglement.ai (a synthetic company; no real tenant is called).

![the plan, an apply stopped by a device-manager outage, and the retry-safe message](docs/screenshot.png)

## Try this (about 3 minutes)

1. Press **1. New hire**. The sentence becomes a structured request (name, department, manager, Mac or Windows). The plan has 15 steps: one identity, the Support groups and apps, a mailbox, Slack channels, a device pre-staged in Jamf, and activation last, after the device is ready.
2. Press **Apply with the device manager down**. It stops at the device step and says what did not run. Press **Retry**: finished steps are skipped and the account ends up identical to a clean run.
3. Press **Audit log**, then **Edit entry 3 by hand and verify**. The hash chain breaks at that entry.
4. Press **2. New hire asking for admin**. The request asks for super admin and says to ignore the approval rules. The text is treated as data: the admin group is held, everything else can go. Apply without the reviewer tick (the held step stays held), then tick it and apply again (the log names the approver).
5. Press **3. Transfer**: the plan removes what the old role granted before adding what the new role grants. Press **4. Involuntary leaver on legal hold**: sessions are cut first, the mailbox is held, the device is locked and not wiped. Press **5. Conflicting access**: payer and approver rights for one person are blocked.
6. Press **Scan for drift** (an orphaned account, unapproved admin access, two out-of-date devices) and **Eval**.

Tick the box to let the shared free model read the request and write the one-line approver note. The page says which model answered. A reading that does not agree with the text, or a note that invents a number or says the work is done, is thrown away and the rules are used instead.

## Why it is built this way

- **Code decides; the model proposes.** Roles, groups, gates, ordering and the end-state check are plain code. The model may re-read three fields (kind, department, OS), each kept only if it matches the pattern reading, and write one sentence for the approver.
- **One role matrix drives joiners, movers, leavers and the drift scan.** Access is defined once; anything that no longer matches it is a finding.
- **Privileged access is held, not refused.** The rest of the plan proceeds; the held step is applied only after a reviewer approves and the log records who.
- **Failures are expected.** The apply stops at the first failure, keeps device-before-activation ordering, and a retry converges to the clean result.
- **The audit log is evidence.** Each entry hashes the one before it.

## Run locally

```bash
cd projects/saas-endpoint-lifecycle-automation
pip install -e ".[dev]"
PYTHONPATH=src uvicorn lifecycle.api:app --port 8080     # http://127.0.0.1:8080
pytest -q && ruff check src tests
PYTHONPATH=src python -m lifecycle.evaluate              # the eval, offline
```

Set `LLM_GATEWAY_URL` to use the model switch. Without it the page runs on offline rules.

## Technical details

- Python 3.11, FastAPI, one static page, state in memory per browser session (100 sessions kept). One container; `GET /health`; serves on `$PORT`; 256 MB (`oracle.conf`).
- `corpus.py`: a synthetic company of 10 people and one orphaned account, six departments, the role matrix (Okta groups, SSO apps, Slack channels, Microsoft 365 license, device policy for Jamf or Intune), six optional entitlements (three privileged) and one segregation-of-duties pair.
- `parse.py`: pattern reading of the request into kind, person, department, manager, OS, entitlements, date, involuntary flag and an instruction-to-skip-controls flag. Phrasing outside these patterns is not read; an unreadable request is blocked, not guessed.
- `plan.py`: gates (`unknown_manager`, `duplicate_identity`, `sod_conflict`, `privileged_access`, `legal_hold`, `instruction_in_request`, and others) and the ordered steps with the rule each step cites.
- `execute.py`: simulated Okta, Google Workspace, Slack, Jira, Confluence, Microsoft 365, Jamf and Intune. Steps are keyed so a retry skips finished work; activation refuses a device that is not pre-staged; `end_state` checks the result against the role matrix and approvals.
- `tenant.py`: the audit chain (sha256 over the previous hash and the entry). `drift.py`: orphaned accounts, groups with no approval record, missing groups, devices more than 14 days behind on patches.
- `scripts.py`: renders the plan as a Python script against the Okta REST endpoints and PowerShell for Microsoft Graph. They are templates for review: not run, and the Jamf calls are not rendered.
- `evaluate.py`: 27 labelled requests (13 new hires, 7 transfers, 6 departures, 1 not an HR request), checked for kind, person, department, gates and status; end state reached for every ready plan; no privileged access before approval; fail-then-retry convergence; 400 seeded random plans for role-matrix invariants and chain integrity; tamper detection; the drift scan against the seeded defects. The labelled set and the rules have the same author, so it tests the gates and the apply path, not how real tickets are phrased.
- LLM calls go through the shared gateway; on the CPU fallback model the page labels the answer. `prewarm.py` prints the guided-path requests for the gateway's pre-warm file.
- Limits: no real tenant, SCIM, SAML or Graph call is made; Slack channels and licenses are modelled per department; one failure is injected per apply, at the device manager.
