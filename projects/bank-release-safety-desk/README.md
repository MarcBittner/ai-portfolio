# bank-release-safety-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A release desk for a software platform whose customers are community banks. When the platform is down, a bank cannot open accounts, so a release has to be safe, reversible, and leave evidence behind. An engineer describes a change in plain English. The desk works out what is being changed, checks it against release rules, plans a ringed rollout from the month's error budget, rehearses that rollout against a big-bang release, and writes the change record an auditor asks for. A named person must approve before anything is released.

**Live:** https://bank-release-safety-desk.demo.tanglement.ai. All data is synthetic and nothing is ever deployed.

## Try it in three minutes

1. Press **Friday month-end schema migration (risky)**. On the left is what the desk understood and the sentence each field came from. On the right are findings, four of them blocking: the migration breaks the running version, it reaches all 112 banks at once, it is planned for month end on a Friday afternoon, and the rollback has never been rehearsed. Each has a short model note, labelled with the model that wrote it.
2. Open **2. Rollout plan and rehearsal** and press **Rehearse the rollout**. The ringed plan trips at 25% of banks, rolls back, and burns 11.75 minutes of the month's 21.6-minute error budget. The same release sent to every bank at once burns 53 minutes and breaches the contractual uptime.
3. Go back, press **Apply every default fix**, and rehearse again: the migration is split into expand and contract, the window moves to Tuesday 10:00, the rollback is rehearsed, and the rollout passes every ring with no budget burned.
4. Change **Error budget used** to 22 minutes and press Set: a change freeze appears as a blocking finding with no default fix. Set it back to 5 and it clears.
5. Open **3. Approval and change record**. Release before Approve is refused. Approve, then Release (simulated). The change record shows the controls an auditor looks for (who authorized it, what was tested, how it was monitored, the availability budget) and the audit log is a hash chain.
6. Try **Terraform: wide IAM and new nodes** (a wildcard permission and added spend), **One tenant's ACH limit** and **Dependency bump** (both clean), or write your own change. The **Eval** tab scores the rules against labelled requests with a regression gate.

## Why it is built this way

- Code decides, the model narrates. Reading the request, the rules, the rollout plan, the budget arithmetic, the rehearsal and the record are plain, tested functions. The model only explains a finding, or drafts a maintenance notice for the bank's operations team, in two sentences. Its reply is shown only if every number in it appears in the facts. Otherwise a template is shown and the label says so.
- The error budget is real arithmetic: a 99.95% target over 30 days allows 21.6 minutes. Rollout rings, bake times and the human checkpoint depend on how much is left, and an exhausted budget freezes changes.
- A fix must clear its own finding without creating a new one, and the frozen change cannot be edited after approval.
- Nothing is released without a named approver, and approval is refused while a blocking finding is open.
- The demo works with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/bank-release-safety-desk
pip install -e ".[dev]"
uvicorn releasegate.api:app --port 8031      # open http://127.0.0.1:8031
pytest -q
python -m releasegate.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model notes.

## Technical details

- **Intake** (`intake.py`): regular expressions over the sentences of the request pull out service, version, migration and whether it is destructive, table and rehearsal row counts, rollout scope, day and hour (Pacific), month end, wildcard IAM, rollback and whether it was tested, feature flag, and added instance cost (priced per hour from a small table). The sentence each field came from is returned beside it. Requests are capped at 4,000 characters.
- **Rules** (`rules.py`): nine checks (`CH-001` to `CH-009`), each with a severity, a reason and a default fix. The error budget is `30 days x 24 x 60 x (100 - 99.95) / 100 = 21.6` minutes. The freeze rule has no default fix on purpose.
- **Rollout** (`rollout.py`): risk is a score from the change kind and the open findings. Low, medium and high risk give 2, 4 or 5 rings and 10, 15 or 30 minute bakes (doubled when the budget is low). The rollback trigger is ten times the SLO error rate. The rehearsal is deterministic: a defect model derived from the change (a destructive migration locks the table at 25% of traffic, a thin rehearsal hides a bad query plan at 50%) trips the first ring at or above it. Burn is `(detection + rollback minutes) x share of banks`; the big-bang comparison assumes eight minutes before customers report it. Float totals use `math.fsum`.
- **Session** (`session.py`): in-memory, capped at 200 sessions; every action is appended to a SHA-256 hash chain; `record()` maps the facts to SOC 2 change-management, monitoring and availability controls.
- **Model** (`llm.py`): calls the shared gateway with at most 60 tokens, retries once on HTTP 429, and falls back to a template when the gateway is absent, offline or its reply states an unknown number. At most 30 model calls per session.
- **Eval** (`evaluate.py`): eight labelled requests; per-rule precision, recall and F1, fix re-verification, and whether the rehearsal catches every injected defect with less budget burn than a big-bang release. Floors: F1 0.95, the rest 1.0. Latest table: `eval-report.md`.
- **Deploy**: one 192 MB container, non-root, `$PORT`, `GET /health`, no database and no provider keys.
