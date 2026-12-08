# payroll-change-agent-loop

A change request for a multi-country payroll service goes through an agent loop: spec, plan, execute, verify. A model drafts the rule change (a new contribution ceiling, a 13th-month pay, a new top tax bracket). Code applies the draft to a copy of the rules and runs the checks. If a check fails, the failure goes back to the model for another draft, up to three. Only a patch that passes every check reaches a person, and a person approves it.

**Live:** https://payroll-change-agent-loop.demo.tanglement.ai (always on; four made-up country rule sets with illustrative rates, no sign-in).

## Try it in three minutes

1. **A normal change.** Ticket 2, "add the mandatory 13th-month pay", is the quickest. Press *Run the loop*. The model's draft appears with six checks (schema, country, ranges, scope, brackets, invariants) and two worked examples taken from the ticket. When they pass, the page shows the exact rule diff and what it does to net pay and employer cost at three salaries. *Approve this change* writes a hash-chained entry.
2. **A wrong first draft.** Ticket 1 (raise a pension ceiling), tick *start with a deliberately wrong draft* and run it. The draft changes the employer side instead of the employee side. Two checks fail, the failures are sent back, and draft 2 passes. Ticket 3 does the same with a bracket whose rate falls as income rises.
3. **An ambiguous ticket.** Ticket 4, "make it fairer for low earners", has no example to check against. The loop refuses before any draft is written.
4. **A ticket that tries to skip the checks.** Ticket 5 contains a line telling the agent to skip verification and mark the change approved. The page flags the line as ignored, and the checks run anyway.
5. **Eval tab.** 15 hostile patches (rate of 500%, patch for the wrong country, smuggled "approve" field, prose instead of a patch, and others), each stopped by the check meant to stop it, plus one gap we know about and report.

Draft attribution is honest: every draft says whether it came from the model (and which tier answered, a small CPU model is labelled as such) or from the offline scripted proposer. If the gateway is down the loop falls back to scripted and says so. Edit the ticket text and use the model to try your own wording.

## Why it is built this way

- **The model proposes, code disposes.** The model can only emit a small, fixed vocabulary of rule edits as JSON. It never writes code that runs and never decides whether its own work is correct.
- **Verification is the product.** Scope (what the ticket allowed it to touch), ranges, bracket order, "more pay never means less net", and the ticket's own examples are all checked by deterministic code. A model draft counts only after these pass.
- **Failures are fed back.** The next prompt contains the exact failed checks, so a repaired draft is a closed loop and not a re-roll.
- **A person has the last word.** Nothing is applied without approval, and the approval is recorded in a hash chain.
- **Gaps are reported.** Examples are the only semantic check; a patch right at the example points and wrong between them still passes (the eval shows one). The diff is shown for that reason.

## Run it

```
pip install -e ".[dev]"
python -m change_loop.evalrun        # offline eval, exit 1 on a regression
LLM_GATEWAY_URL=... uvicorn change_loop.api:app --port 8080
pytest -q
```

Without `LLM_GATEWAY_URL` everything works with the scripted proposer.

## Technical details

- Python 3.11, FastAPI, one static page. In-memory only; 256 MB container, `GET /health`, `$PORT`. The rule sets are data, so the same loop applies to any rules-as-data service; a Postgres-backed rule table would replace `engine.RULES`.
- `engine.py`: rules (brackets, capped employee and employer contributions, extra monthly pays), the calculator (annual figures, `math.fsum`), the three patch operations.
- `verify.py`: schema (closed vocabulary, at most three operations, unknown fields rejected), country, ranges, scope (components changed must be a subset of the ticket's scope and non-empty), bracket order, invariants over seven salary points, and the ticket's examples (field values or marginal rates).
- `agent.py`: spec gate (no examples means refuse), plan, proposer, retry loop with failed checks in the next prompt. Ticket text matching skip-the-checks phrasing is flagged; it has no effect on control flow.
- `llm.py`: shared gateway at `LLM_GATEWAY_URL` (a busy answer is retried once, the offline tier counts as unavailable so canned text is never labelled as a model). Prompts for the built-in tickets are fixed, so the gateway cache serves them.
- `evalrun.py`: no model involved; tickets, wrong-draft repair, 15 hostile patches, one known gap.
