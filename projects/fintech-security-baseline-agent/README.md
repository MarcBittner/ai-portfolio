# fintech-security-baseline-agent

![security baseline agent](docs/screenshot.png)

The first thing a first security hire would build for a company that holds customers' money: a security baseline that collects its own evidence.

It works on a made-up card-and-payouts fintech (Terraform, an identity provider, laptop management, source control, logs, backups and two AI agents). An agent reads that estate with read-only tools, finds 12 planted gaps, and clears 3 look-alikes that a keyword scan would flag. Each finding carries its source file and line, re-read a second time to confirm. Fixes are proposed, never applied, and ranked by risk removed against the friction they add. An assistant answers the questions a bank partner sends, citing its evidence, or says it has none.

**Live:** https://fintech-security-baseline-agent.demo.tanglement.ai (synthetic data, no sign-in)

## Try this (3 minutes)

1. **Baseline** tab: press *Run baseline*. Watch the plan, tool calls, findings and the verification step stream in.
2. **Findings**: open *DATA-01*. The KYC bucket is public; the evidence is the exact Terraform line. The marketing bucket, the public load balancer and the break-glass role are listed as *considered and cleared*, with the reason.
3. **Work queue**: ranked by risk removed against friction. Key rotation is deferred on purpose, because the release freeze it needs costs more than the risk it removes.
4. **Ask**: *How quickly is access removed after someone leaves?* gets a cited answer. *What is our FedRAMP authorization status?* gets no answer, because nothing was collected for it.
5. **Guard**: reading the sponsor-bank ledger account and applying a fix are both blocked and logged. Run with a 5-call budget and it stops. On *Baseline*, the kill switch stops a run mid-way.
6. **Eval**: precision and recall against the planted issues, next to a plain keyword scan of the same Terraform.

*Explain with model* and *phrase with model* call a small shared model. Each answer says which tier produced it; the severity and the evidence answer always come from code.

## Run locally

```bash
cd projects/fintech-security-baseline-agent
pip install -e ".[dev]"
PYTHONPATH=src uvicorn baseline.api:app --port 8080
PYTHONPATH=src python -m baseline.evaluate   # prints the eval, exits 1 if the gate fails
pytest -q && ruff check src tests
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. The sandbox is files in `src/baseline/sandbox/` plus a seeded generator in `seed.py`. Runs in a 256 MB read-only container.
- **Evidence:** Terraform is read with a small line-based reader (a subset of HCL, not a full parser) so each citation is `file:Lnn`. Records from the identity, device, CI, log, backup and agent sources are cited as `file#section[key=value]` with the cited fields. `estate.resolve` re-reads the place and the finding is marked verified only if the excerpt matches. Absence (no money-movement alert) is cited as an empty lookup. The one static cloud key in a workflow file is masked in all output.
- **Checks:** twelve functions in `checks.py`. Severity is chosen there. A look-alike is cleared only when compensating evidence exists: the break-glass role needs both its tags and a `breakglass_use` alert in the log config; remove the alert and it is reported (tested).
- **Guard:** `guard.py` is the only path to a tool. It enforces the account allow-list, read-only tools, a tool/account match, a call budget and a kill switch, and writes an audit line for every attempt including refusals. The ledger account's file exists in the sandbox and is never read (tested against the audit log).
- **Work queue:** weight = severity (5/4/3/2); decision is *defer* when friction minus risk removed is 2 or more, *this sprint* for high and critical, otherwise *next sprint*.
- **Assistant:** token retrieval over control statements, their current status and the findings that fail them. It abstains when too few query terms match. The model, when used, sees one control's status and nothing else; its text is shown only if every `[id]` it cites was in that context and it adds no new number. The evidence answer is always shown first.
- **LLM:** `LLM_GATEWAY_URL` points at the shared gateway (cache, free hosted models, small CPU model, offline). The tier and label returned by the gateway are displayed. On the offline tier or any error the template text is used.
- **Eval:** `evaluate.py`. The planted-issue list is typed by hand and shares no code with the checks. Reports precision and recall for the agent and for a keyword scan (which flags all three look-alikes and finds 3 of 12), the guard cases (out of scope, write tool, wrong account, kill switch, budget), and eight assistant questions including two it must refuse. `GET /api/eval` serves the same result.
- **Not done:** no live cloud connectors (the sandbox stands in), controls CC3.2 and CC9.2 are shown as *not assessed* because no evidence source exists for them, and the SOC 2 wording is paraphrased, not the AICPA text.
