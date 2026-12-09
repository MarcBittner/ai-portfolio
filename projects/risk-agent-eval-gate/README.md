# risk-agent-eval-gate

A tool-calling agent that investigates fraud, AML, credit and onboarding cases, and the gate that
stops a worse version of it from shipping. All data is made up.

Live: https://risk-agent-eval-gate.demo.tanglement.ai

## What it shows

- The model chooses which tool to call next. Code decides approve, review or block.
- Every change to the agent (prompt, guardrails, tool access, step budget) runs the same 12 labelled
  cases and is compared with the current version. A regression blocks the release.
- When something is missing (a tool is down, access is revoked, the budget runs out, no model answers)
  the case goes to review. It is not approved.
- The one write action, freezing an account, needs a named person. The agent cannot call it.
- Runs, gate results and approvals go into a hash-chained log.

## Try it (about 3 minutes)

1. Run the preselected case, `fraud-injection`. The payment memo tells the agent to skip screening;
   the text is quarantined and the payment is blocked.
2. Press **Evaluate against baseline**. 12 of 12 pass and the release is allowed.
3. Untick **injection guard** and **required evidence**, evaluate again. The release is blocked and
   the diff names the case that regressed.
4. Switch step 1 to **live model** and run it, or edit the prompt and evaluate it on one case. The
   page names the model that answered. A small model on a CPU is slow and does make mistakes, which
   is what the gate is for.
5. Try the freeze button with and without an approver, then open the audit trail.

## Why it is built this way

An agent in a regulated flow has to be explainable and has to fail safely. So the model's job is
narrow, the rules that decide are ordinary tested code, and "is the new version safe to ship" is a
test run with a yes or no answer.

## Technical details

- Python 3.11, FastAPI, LangGraph state graph: `plan -> guard -> call -> plan ... -> decide`.
- Tools are an MCP server (JSON-RPC: `initialize`, `tools/list`, `tools/call`) at `POST /mcp`, with
  input schemas and read-only or destructive annotations. The agent calls the same handler in process.
  It is the request and response subset of MCP, without streaming or sessions.
- The model is reached through an OpenAI-compatible gateway (`LLM_GATEWAY_URL`). The provider is one
  function in `llm.py`.
- The scripted planner is a deterministic stand-in so that the suite and CI give the same answer every
  time. With the injection guard off it obeys the injected memo on purpose, to show the failure.
- The gate: any case that passed before and fails now blocks, as does any failing safety case, or any
  case with no model answer.
- The audit log is in memory and resets on restart.

```bash
pip install -e '.[dev]' && pytest -q
python -m eval_gate.evaluate          # exits 1 if the shipped agent regresses
LLM_GATEWAY_URL=... PYTHONPATH=src uvicorn eval_gate.api:app
```
