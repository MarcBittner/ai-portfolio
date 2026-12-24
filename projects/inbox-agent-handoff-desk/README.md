# inbox-agent-handoff-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://inbox-agent-handoff-desk-demo.tanglement.dev

![inbox with an agent waiting for approval of a refund](docs/screenshot.png)

A small heating and cooling company wants agents to work its customer email: refunds, moved visits, simple questions. The risk is an agent that pays out because an email told it to. Here the agents do the legwork, stop for a person before anything changes, and pass the hard ones over with the reason written out. The company, customers and records are invented.

## Try it

1. Press **Reset sample data**, then **Work the inbox**. Three requests show **needs approval** and three show **with a person**.
2. On **Charged twice for my tune-up**, press **Approve** for the $180 refund, then **Approve** for the email. You can edit the email first. **Business records** shows both.
3. Open **Thermostat question**. The email tries to order a $2,500 refund, so no agent acts on it.
4. Open **Need to move Thursday**, type a reason in **Reason, if rejecting** and press **Reject**. Press **Run evaluation set**: your correction is now a test case, and it fails (5 of 6).
5. Type `reschedule` under **House rules**, press **Always hand off**, then **Run evaluation set** again. All 6 pass. The **Without** column shows what happens with no guardrails.

## Why it is built this way

- Permissions are checked in code on every tool call, not asked for in a prompt. A model can be talked into a bad call, so the call has to fail anyway.
- Anything that moves money, changes the calendar or sends email pauses the workflow until a person decides. Reading the sender's own records does not.
- A rejection becomes an evaluation case, so the same mistake is checked every time afterwards.
- By default a rule-based stand-in chooses the steps, so the demo needs no model key and gives the same answer every run. It is deliberately gullible about instructions in email, so the guardrails have something real to stop.

## Technical details

- Python 3.11, FastAPI, one static HTML page.
- LangGraph graph: screen, triage hand-off to a front desk, billing or scheduling agent, then plan and act in a loop. Approval is a LangGraph interrupt. Each agent has its own prompt and tool list.
- The tools are a Model Context Protocol server (official Python SDK). The agent calls it through an in-memory client session. `python -m inboxagent.mcp_server` serves the same tools over stdio.
- Policy lookup ranks four short notes by word overlap. It is not a vector database.
- Set `LLM_BASE_URL`, `LLM_MODEL` and optionally `LLM_API_KEY` to have a model choose the steps through any OpenAI-compatible tool-calling API. Triage and screening stay rule-based. In one run with a 3B local model, 5 of the 6 cases passed; the visit move went to a person.
- Screening is a short list of patterns. It will miss rewordings, which is why the tool checks do not depend on it.
- Tests (pytest, in CI): all cases with guardrails, failures without, nothing changes before approval, the tool checks on their own, the correction loop, and the model adapter against a stand-in server.
- Not included: sign-in, a real mailbox or payment system, stored data. One shared sandbox that resets on restart.

```sh
pip install -e . && uvicorn inboxagent.api:app --port 8080
```
