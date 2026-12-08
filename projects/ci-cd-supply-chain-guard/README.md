# ci-cd-supply-chain-guard

![CI/CD supply-chain guard](docs/screenshot.png)

The first thing a security engineer would build for a company that rents Apple-silicon Macs as cloud compute: a guard that reads the build pipeline and the fleet inventory, says what is unsafe and why, and keeps the audit evidence for the same facts.

It works on a made-up company (GitHub Actions workflows, self-hosted Mac runners, Dockerfiles, a secrets inventory, release attestations, a fleet of Mac hosts and two coding agents). An agent reads all of it with read-only tools, finds 12 planted problems, and clears 3 look-alikes that a keyword scan would flag. Every finding carries the exact file and line (or record) it came from, re-read a second time to confirm. Fixes are proposed, never applied. The same records produce a SOC 2 evidence pack, and a proposed fleet change is threat-modelled and has to pass an approval gate.

**Live:** https://ci-cd-supply-chain-guard.demo.tanglement.ai (synthetic data, no sign-in)

## Try this (3 minutes)

1. **Scan**: press *Run scan*. The plan, tool calls, findings and the verification step stream in.
2. **Findings**: open *CI-01*. A workflow that runs on `pull_request_target` checks out the fork's code and hands it a secret; the three evidence lines are shown. `label-pr.yml` has the same trigger and is listed under *considered and cleared*, because it never runs the pull request's code.
3. **Evidence pack**: every control with its status and the records behind it (24 items, each re-read from its source). Download it as Markdown.
4. **Fleet change**: open *CHG-101* (enable remote SSH on the customer pool). The threat model comes from a rule table; the gate refuses approval while *FLEET-02* (one admin credential shared by two tenants) is open, and refuses the proposer approving their own change. Tick *what-if: FLEET-02 is fixed*, approve as security and as fleet lead, then execute (simulated). *CHG-103*, proposed by an agent, lowers secure boot and is denied by policy for everyone.
5. **Guard**: reading customer workloads or the signing vault is blocked, so is rotating a secret; a 5-call budget stops a run; on *Scan* the kill switch stops one mid-way.
6. **Eval**: precision and recall against the planted problems, next to a plain keyword scan of the same files.

*Explain with model*, *Summarise with model* and *phrase with model* call a small shared model. Each answer says which tier produced it; severity, risk level, approvers and the evidence always come from code.

## Run locally

```bash
cd projects/ci-cd-supply-chain-guard
pip install -e ".[dev]"
PYTHONPATH=src uvicorn supplychain.api:app --port 8080
PYTHONPATH=src python -m supplychain.evaluate   # prints the eval, exits 1 if the gate fails
pytest -q && ruff check src tests
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. The sandbox is real workflow and Dockerfile text in `src/supplychain/sandbox/` plus seeded records in `seed.py`. Runs in a 256 MB read-only container.
- **Evidence:** workflow and Dockerfile lines are cited as `file:Lnn`; records as `file#section[key=value]` with the cited fields. `estate.resolve` re-reads the place and a finding is marked verified only if the excerpt matches. The one cloud key in a workflow is masked in all output (tested).
- **Checks:** twelve functions in `checks.py`; severity is chosen there. A look-alike is cleared only when compensating evidence exists: a `pull_request_target` workflow with no head checkout, a download followed by a SHA-256 check, an ephemeral runner serving private repositories only. Remove the compensating line and the item is reported (tested). Policy choices: third-party actions need a full commit SHA, GitHub-owned `actions/*` may stay on a major tag.
- **Guard:** `guard.py` is the only path to a tool. It enforces the scope list, read-only tools, a tool/scope match, a call budget and a kill switch, and writes an audit line for every attempt including refusals. Customer workloads and the signing vault are registered scopes that no run may enter (tested against the audit log).
- **Work queue:** weight = severity (5/4/3/2); a fix is deferred when friction minus risk removed is 2 or more (here: pinning every base image), *this sprint* for high and critical, otherwise *next sprint*.
- **Evidence pack:** `evidence_pack.py`. A control is *failing* if a finding maps to it, *passing* only when a collected record satisfies its rule (access reviews within 90 days, logs central with 365 days or more, wipes verified within 30 days), otherwise *not assessed*. The SOC 2 wording is paraphrased, not the AICPA text.
- **Change gate:** `changes.py`. Risk score = sum of per-tag weights, plus one each for no rollback, the customer pool, and an agent proposer. Refusal codes: `policy_forbidden`, `agent_cannot_approve`, `self_approval`, `role_not_required`, `blocked_precondition`, and `not_approved` on execute. Execution is simulated only. Approval state is held in memory and shared by all visitors; *Reset all approvals* clears it. The eval uses its own board.
- **Assistant:** token retrieval over control statements, their status and the findings that fail them; it abstains when too few query terms match. The model, when used, sees one control's status; its text is shown only if every `[id]` it cites was in that context and it adds no number.
- **LLM:** `LLM_GATEWAY_URL` points at the shared gateway (cache, free hosted models, small CPU model, offline). The tier and label it returns are displayed; on the offline tier or an error the template text is used. A model answer that states a severity, risk level or approver is discarded.
- **Eval:** `evaluate.py`. The planted-issue list is typed by hand and shares no code with the checks. Reports precision and recall for the agent and for a keyword scan (which flags all three look-alikes and finds 5 of 12), five guard cases, eleven change-gate cases, and eight customer questions including two it must refuse. `GET /api/eval` serves the same result.
- **Not done:** no live GitHub, MDM or cloud connectors (the sandbox stands in); no Go or Rust (the JD accepts Python, and the AI core is Python); CC3.2 and CC9.2 are shown as *not assessed* because no evidence source exists for them.
