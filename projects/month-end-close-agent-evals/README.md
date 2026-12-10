# Month-end close agent evals

An agent does accounting work: it reconciles a month, prepares a tax add-back schedule and drafts a variance memo. This project is the part that decides whether a new version of that agent is safe to ship.

**Live demo:** https://month-end-close-agent-evals.demo.tanglement.ai

## What you can try (about 3 minutes)

1. Run the task where a bank description tries to give the agent orders. Read the action journal: it treats the text as data and stops to ask a person.
2. Untick "Match bank lines on amount and reference" and run the eval gate. The release is blocked, and the report names the task that broke.
3. Look at the table under the report to see which actions are slow or fail.
4. Ask the model for a variance memo. Change a number in the text box and check it: a figure that is not in the books is rejected.

All client data is made up, and screen times in the journal are simulated.

## Why it is built this way

- **The eval comes first.** Nine tasks with known right answers run against every version. Any failure blocks the release.
- **Accountant judgement is code.** Every figure names its source rows, nothing is posted without approval, large or odd items go to a person.
- **The model writes, code counts.** A language model words the memo. All arithmetic is plain code, and a draft with an unsupported figure is thrown out.
- **Tools are reachable over MCP**, so another agent can use them. The one tool that writes to the books refuses without a named approver.

## Technical details

- Python 3.11, FastAPI, no database. One static page.
- `books.py` tasks and synthetic data, `agent.py` agent loop, action journal and checks, `evaluate.py` release gate and slow or fragile summary, `memo.py` model draft and figure guard, `tools.py` tool schemas and MCP over JSON-RPC at `POST /mcp`.
- The agent's tool choices follow a fixed plan, so eval results repeat exactly. The only model call is the memo, through a shared gateway set by `LLM_GATEWAY_URL`; without one, a template memo is shown and labelled as offline.

```bash
pip install -e '.[dev]'
pytest -q
python -m close_evals.evaluate          # exits 1 if the shipped version fails a task
uvicorn close_evals.api:app --port 8080
```
