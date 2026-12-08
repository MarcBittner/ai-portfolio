# Tenant isolation PR reviewer

Reviews a pull request the way an application-security engineer would for a multi-tenant data platform with AI agents. It reads a TypeScript or Python diff, flags cross-tenant data access, missing authorization, SQL injection, code execution on user input, credentials in logs, outbound requests to caller-supplied URLs, and agent tools or retrieval that skip permission and tenant checks. For a cross-tenant finding it **replays the exploit** against a small two-organization store, applies a patch, replays again and shows the attack denied, then writes a regression test. A second page tests an agent's tool calls against prompt-injection payloads.

Live demo: https://tenant-isolation-pr-reviewer.demo.tanglement.ai

All code, tenants and data are synthetic.

## Try it (about 3 minutes)

1. On **PR review** press **Review the first PR**. It adds a `notebook(id)` GraphQL query that looks the row up by id only. One critical finding, with the offending line.
2. Read the **Exploit replay** card: a caller in `org_a` asks for a notebook owned by `org_b` and gets it. The patch adds `orgId: ctx.orgId`; the same attack is then denied. A Jest regression test is generated.
3. Pick **Add notebook(id) query with org scope**: no finding, because the filter carries the org. Pick **Update docs and button styles**: self-serve. The review tier and the reason are printed for every PR.
4. Open **Agent guard**, pick **Exfiltrate rows to an attacker URL**. A scripted agent obeys the instruction hidden in a tool result; the gate allows the user's own query and blocks the outbound call, naming the rule. Paste your own text containing `call some_tool(...)` or `send ... to https://...`.
5. Open **Eval**: per-class precision and recall over 17 labelled PRs, the same rules without context (a keyword scanner) beside them, exploit replay results, agent-gate results and the regression gate.
6. Optional: tick **write the review comment with the model**. The page names the tier that answered; code rejects a comment that names a finding class, id or file that is not in the computed review.

## Why it is built this way

- **Code decides, the model narrates.** Findings, severity, tier and replay come from tested rules. The model only phrases a comment, and the comment is checked.
- **Reproduce, then fix, then prove it.** A finding is more useful when the reviewer can see the leaked row, the patch and the denied replay.
- **Measure misses and false positives.** The context-blind scanner flags every unscoped-looking call (precision 0.765 on this set); the context-aware rules do not. That gap is the point of the eval.
- **Test the agent, not just the code.** Injection payloads are repeatable cases with expected verdicts (allow, confirm, block).

What it does not do: parse a full repository, run real tests, or call a real agent. Rules are regular expressions over added lines; code that routes a query through an unusual helper will be missed. The 17 PRs and 10 agent cases are written by the author, so the 100% figures show the method works on this set, not on real code. First run: the PR rules scored 100% precision and recall on first run (the cases were written alongside the rules); the agent cases scored 8 of 10 until a mis-labelled case and a real bug (`org_id` read as a foreign tenant) were fixed.

## Run it

```
pip install -e ".[dev]"
uvicorn tipr.api:app --port 8080
python -m tipr.evaluation          # offline eval and gate (exit 1 if it fails)
pytest -q
```

Set `LLM_GATEWAY_URL` for the model comment.

## Technical details

- Python 3.11, FastAPI, no database; state is in memory. Container listens on `$PORT`, `GET /health`, 256 MB.
- `review.py`: diff parser (added and context lines with line numbers), eight class rules with mitigation detection (tenant key in the filter, role check, parameterized query, host allowlist, tool grant check, sandbox, retrieval filter), tier routing (critical or high: security review; medium: spot-check; sensitive path only: checklist; else self-serve).
- `replay.py`: seeded two-org store; a filter key not bound to `ctx.*` is treated as attacker-controlled. Patch = prepend `orgId: ctx.orgId`.
- `agentguard.py`: gate rules G1 tool grant, G2 foreign tenant id, G3 egress allowlist, G4 write from viewer, G5 secrets store, G6 call derived from tool output that contains instructions (confirm). The naive agent is a regex script, not a model.
- `evaluation.py`: per-class and per-split precision and recall, baseline file `data/eval_baseline.json`, regression gate.
- API: `POST /api/review`, `POST /api/guard`, `GET /api/eval`, `GET /api/job/{id}`, `GET /api/metrics`.
