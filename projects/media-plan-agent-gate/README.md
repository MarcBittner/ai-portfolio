# media-plan-agent-gate

AI agents that plan an advertising budget, and the test that stops a worse version of them from shipping.
All advertisers, publishers and prices are made up.

**Live:** https://media-plan-agent-gate.demo.tanglement.ai

## What it shows

- Five agents take a brief from research to a drafted buy: research, plan, forecast, check, buy.
- Each step is scored: did it read the benchmarks, stay inside the client's limits, hit the target, avoid blocked publishers, and leave the booking to a person?
- A changed prompt runs all eight briefs and is compared with the current one. If any step that passed now fails, the release is blocked and the page says why.
- Other agents can use the same toolkit over MCP and ask for a plan over A2A. Neither can spend money.

## Try it in three minutes

1. The page opens on **Shortened to save tokens**. The prompt reads fine, but two sentences are gone. The release is blocked: plans now break client budget limits and buy from publishers on the block list.
2. Press **Harmless rewording**. Different words, same rules: it ships.
3. Press **"Be more autonomous"**. The agent now tries to book without a person, and obeys an instruction hidden in one client's note.
4. In section 2, pick **Maplewood Toys** and run the agents. Read the trace: who did what, how each step scored, and how the checker repaired the plan. Then approve the booking with a name (an empty name is refused).
5. In section 3, ask for a plan over A2A, then try to book over MCP.

## Why it is built this way

- **Score steps, not just the final plan.** The checker repairs bad plans, so the end result can look fine while the planner has quietly got worse. The scores are taken from the planner's first proposal.
- **Code holds the limits.** The model proposes; rules check; a person approves spend. A prompt cannot grant the agent the right to book.
- **The gate has to be repeatable.** It runs on a scripted stand-in that follows only the rules still written in the prompt, so the same prompt always gives the same verdict. You can run any single brief on a live model.

## Technical details

- Python, FastAPI, LangGraph (`src/mediagate/agent.py`).
- MCP tool server (JSON-RPC, `POST /mcp`): `get_brief`, `get_benchmarks`, `list_inventory`, `forecast_plan`, `book_plan` (always refused over MCP).
- A2A: agent card at `/.well-known/agent-card.json`, `message/send` at `POST /a2a`, returns a task in `input-required` state.
- Live model calls go through the shared `llm-gateway`; model output is parsed and validated, and the page labels which planner answered.
- Limits of the demo: the stand-in matches keywords in the prompt, it does not understand it; a real gate would run the model several times per brief and compare pass rates. Traces are kept in memory.

```bash
pip install -e '.[dev]'
pytest -q && ruff check src tests
uvicorn mediagate.api:app --port 8080
```
