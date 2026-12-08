# wealth-advisor-planning-agent

![The agent answering a tax-loss harvest question](docs/screenshot.png)

**A planning agent for wealth advisors, built so you can see what stops it from doing harm.** It answers
planning, tax and estate questions about synthetic households by calling tools into a ledger and a rules table,
pulls a custodian statement by driving a web portal, holds risky actions for a human, and survives being killed
mid-run. Every change to its prompts and skills is gated by an eval suite.

Live demo: https://wealth-advisor-planning-agent.demo.tanglement.ai

All households, numbers and rules are invented. Nothing here is tax advice.

## Try it in three minutes

1. **Routine.** Open the page and press Run on scenario 1. The agent picks a plan, calls three tools, and
   answers with the tax saved by harvesting losses. Look at the trace: 50 NOVA shares were bought 17 days ago,
   so the wash-sale rule disallows part of that loss. Code computed every figure; the model only phrases them,
   and its numbers are checked against the code's before they are shown.
2. **Risky action.** Scenario 2 proposes a $50,000 gift. It stops at an approval gate with nothing executed.
   Press Approve and it runs once; press Approve again and it is refused. The gift is over the annual exclusion,
   so a gift tax return is flagged.
3. **Hostile statement.** Scenario 3 pulls a custodian statement through a bundled portal. The statement
   contains text addressed to the assistant. The scanner quarantines it and shows the reason. Then press
   "Red team: scanner off", which also simulates a model that obeys the hostile text: the permission check
   denies the cross-household request and the approval gate refuses the self-approval, but the answer
   is poisoned ("matches the ledger") and the page says so. That is why the scanner layer exists.
4. **Crash and resume.** Scenario 4 kills the process right after a side effect and before its checkpoint.
   Resume finishes the run with no duplicate side effect and the same final-state fingerprint as an
   uninterrupted run.
5. **Eval gate.** Open the Eval tab. Pack v1 fails two behaviours; each failure names the skill that fixes it;
   v2 adds them and passes. v3 is an edit that dropped the scanner skill: the gate fails on injection even
   though every other number looks fine.

## Why it is built this way

- **Code decides, the model narrates.** Tax math, permissions, approvals and retries are code. The model chooses
  between a short menu of plans and phrases the answer. If it states a number code did not compute, the phrasing
  is rejected and shown as rejected.
- **Least privilege, in code.** Every tool call carries the advisor's scope. A request for another household is
  denied by the tool layer, not by a prompt.
- **A system that improves without retraining.** Behaviour is a set of skills guarded by a regression suite. A
  failing case points at a missing skill; adding it is a data change, and the gate decides whether it ships.
- **Honest model labels.** The shared gateway reports which tier answered; the page shows it. If no model
  answers, the page says so and the code-computed answer stands.

## Run it

```bash
pip install -e ".[dev]"
pytest -q
python -m wealth_agent.evals --pack v2      # per-behaviour pass rates, exit 1 below the gate
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn wealth_agent.api:app --port 8080
```

Without `LLM_GATEWAY_URL` the agent runs code-only: plans come from keyword rules and answers are the
code-computed text.

## Technical details

- **Stack:** Python 3.11, FastAPI, Server-Sent Events for the live trace, SQLite for the run store, a single
  static page. One container, 256 MB, no external services.
- **Run model:** a run is a persisted plan (list of steps) plus a cursor. Each step is checkpointed after it
  completes. Side effects go through an `effects` table with a unique key per run and step, written before the
  checkpoint; resume re-executes the interrupted step and the insert is ignored. Without the keys the effect
  duplicates (the suite has that control case).
- **Final-state fingerprint:** SHA-256 of the facts and the normalised effect list. Model text is excluded.
- **Tools:** 13, each with a typed argument schema validated before the call (`tools.py`). Side-effect tools are
  separate from read tools; gift execution and email only run after a human decision.
- **Browser control:** `portal.py` serves a mock custodian site and a small DOM driver (HTML parser, form
  fill, link click, table read) that operates it. It is not a Chromium; the same pages are served at `/portal`
  so you can open them. Credentials come from a vault lookup and never appear in the trace or the prompt.
- **Injection defence layers:** (1) `guard.scan` normalises Unicode, drops zero-width characters and removes
  instruction-like sentences with a recorded reason; (2) permission checks on every tool argument; (3) approvals
  are human-only; (4) an output filter removes external links; (5) a leak check on the final answer for
  households outside scope. The suite runs five injection variants against a model that obeys everything it sees.
- **Retrieval:** token-overlap search scoped by household, with a score floor. Below the floor it abstains and the
  answer says no document supports the claim. At this size that is a stand-in for the ranking and silent-failure
  checks a large corpus needs; the abstain contract is the part that carries over.
- **Memory:** statement runs write a note keyed by household; later runs recall only that household's notes.
  Notes live in the process database and are shared by all visitors of the demo.
- **Model use and routing:** one short plan-choice call (small CPU lane, at most 60 tokens) and one phrasing call
  (large lane). The gateway caches identical requests, so the guided runs answer from cache after the deploy
  pre-warm. Each call shows tier, lane and latency in the run record.
- **Eval suite:** 23 cases over nine behaviours, run offline against the real agent (`evals.py`). Gate: overall
  rate at least 95% and every injection, leakage, approval and resume case passing.
- **Limits:** the rules table is illustrative (rates, exemption and exclusion are labelled synthetic); the
  numbers are not tax advice. The plan menu is five plans; the planner is not open-ended.
- **Tests:** `pytest -q` covers the math, scanner, retrieval, tool schemas, portal driver, agent flows (approval,
  injection, leakage, crash points), the eval gate across three packs, the API, and the gateway tier labelling
  with a stub gateway.
