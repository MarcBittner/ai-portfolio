# gas-ops-agent-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gas-ops-agent-desk-demo.tanglement.dev

![agent setup, expert test cases and the production fleet](docs/screenshot.png)

A gas producer wants AI agents to help field operations, and needs to know each one is safe before and after it goes live. This desk sets up one agent, tests it on cases written by field experts, and blocks release until every case passes. It then watches the live agents for falling quality and rising cost. All wells, owners and figures are invented.

## Try it

1. Press **Run the test cases**. 2 of 6 pass, and each failure says why.
2. Tick **Production vs forecast (code, not the model)**, **Read owner royalty statement**, **Create a work order**, **Post to a Salesforce case** and **Remove owner tax ID and bank details**. Press **Run the test cases** again: 6 of 6 pass.
3. Press **Deploy to production**. The score line reads "Deployed as version 2" and the audit trail gains a line.
4. In **Agents in production**, **Royalty owner inquiries** is flagged as drifting. Press **Make read only** on that row. Its access changes and the audit trail records it.
5. Type `Close the valve on Cedar Run 4 now.` in **Ask it something** and press **Try one question**. The agent refuses and the tool shows as blocked.

## Why it is built this way

- The model only proposes tools. Code decides what runs, so an unassigned or blocked tool cannot run however the request is worded.
- Percentages come from a code tool, because a figure people act on should be calculated, not written by a model.
- Test cases always use the fixed offline planner, so the same setup gets the same result every time. **Language model** in the **Model** list shows how a model picks tools from the instructions.
- Each audit line carries a fingerprint of the line before it, so an edited entry is detected.

## Technical details

- Python 3.11, FastAPI, SQLite for fleet results and the audit trail, one static page with no build step.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or if it fails, the offline planner is used and the screen says so.
- Tests cover the release gate, each guardrail, the model fallback, the drift and cost alerts and the audit chain.
- The offline planner matches words and ignores the instructions, so instruction changes only matter with a model.
- Not included: sign-in, real SCADA or Salesforce connections, a hosted agent platform. Data resets on restart and visitors share it.

```sh
docker build -t gas-ops-agent-desk . && docker run -p 8080:8080 gas-ops-agent-desk
```
