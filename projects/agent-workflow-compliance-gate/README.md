# agent-workflow-compliance-gate

![review screen](docs/screenshot.png)

A compliance gate for AI agents and automation workflows in a consumer fintech. It reads one row per workflow and checks what a platform engineer has to get right before an agent touches customer data or money: is personal data redacted before it reaches a model, is every step written to an audit log, does the workflow pass its own evaluation suite, does a person approve each money movement, how much power does its tool server (MCP) have, and is there a runbook. A language model explains each problem in plain words; it never decides whether something is a problem, and nothing changes until a person approves it.

**Live:** https://agent-workflow-compliance-gate.demo.tanglement.ai. All data is synthetic.

## Try it in three minutes

1. Press **Analyze the sample**. Six workflows load and seven problems appear, ranked by a computed priority. Press **Explain** on any card: the label says which model wrote the sentence.
2. Find **Personal data sent to a model without redaction** on dispute-triage. Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries. Press Apply before Approve on another card: it is refused.
3. Open **Admin-scope tool server** on card-limit-agent. That workflow also moves money, so approval is blocked: the payments owner has to agree. The same finding on fraud-explainer (no money) can be approved.
4. Pick the **edge cases** sample: an evaluation pass rate of 0.899 against a 0.9 floor fails, exactly 0.9 passes, and a workflow that is not deployed is not an evaluation finding.
5. Open the **Eval** tab: per-rule precision and recall against hand-written answer keys, and whether every proposed fix really clears its finding without creating a new one.
6. Or paste your own workflow list as JSON on **Bring your data**.

## Why it is built this way

- Code decides, the model narrates. Rules, priorities and gates are plain tested functions. The model's reply is shown only if every number in it appears in the facts; otherwise a template is shown and the label says so.
- Guardrails are checked, not trusted: redaction, audit, evaluation floors and human approval are each a rule with an answer key.
- A fix is only offered if it verifies: the patched list is re-run through the same rules and must clear its finding without creating a new one.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/agent-workflow-compliance-gate
pip install -e ".[dev]"
uvicorn wfgate.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m wfgate.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** A JSON list of workflows: `name`, `deployed`, `pii_fields`, `redaction`, `audit_log`, `eval_pass_rate`, `eval_floor`, `moves_money`, `human_approval`, `mcp_scope` (read, write or admin), `runbook`.
- **Rules** (`engine.py`): `WF-PII-001` personal data without redaction, `WF-AUD-001` no audit log, `WF-EVAL-001` deployed below the evaluation floor, `WF-MONEY-001` money movement without approval, `WF-MCP-001` admin-scope tool server, `WF-RUN-001` no runbook. Priority is severity times 10, plus one per personal field for the redaction rule.
- **Gate.** Reducing the scope of a tool server that moves money cannot be approved here; the payments owner decides. The fix for a failing evaluation is to take the workflow out of production.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded. On a gateway error, an offline tier, or an ungrounded reply, the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted). The audit log is a SHA-256 chain per session. Uploads are capped at 200 KB and 500 workflows; the UI renders text with `textContent` only.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three lists (main, clean, hold-out); per-rule precision, recall and F1; fix re-verification. Floors: F1 0.95, fixes 100 percent. The tests also break a rule on purpose to prove the eval fails.
- **Limits.** Workflow properties are inputs, not discovered from running systems. Fixes are simulated changes to the list.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 192 MB.
