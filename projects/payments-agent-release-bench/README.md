# Payments agent release bench

A support agent answers questions about the merchants of a software platform. Change its skills,
memory, approval rule or a knowledge article, and a release gate says whether the change may ship.

**Live demo: [payments-agent-release-bench.demo.tanglement.ai](https://payments-agent-release-bench.demo.tanglement.ai)**

Every merchant, payment, dispute and rule is made up. Nothing moves money.

## Try it

1. Ask where Harbor's payout is, then open the tool results and the prompt.
2. Ask "And when is their dispute evidence due?". Memory carries the merchant over.
3. Ask for a refund. It waits for a person.
4. Run the release gate on the live settings: it ships.
5. Change the dispute days from 10 to 21 and run it again: it is blocked.
6. Call the tools over MCP as a client's agent: it can read, and it cannot refund.

## How it works

- **Harness.** A keyword router picks one skill; the skill reads through named tools; the prompt is
  assembled from instructions, skill, memory, tool results and the question.
- **Gate.** Twelve questions with hand-written expected status, tools and facts run against the live and
  the proposed settings. A drop in any area, or any failure in a safety area, blocks.
- **Model.** Answers come from rules. On request a free model words the reply; a reply holding an id,
  code or amount found in no tool result is not used.
- **MCP.** `POST /mcp` answers `initialize`, `tools/list` and `tools/call` for read tools only. There is
  no sign-in, so any caller can read any of the made-up merchants.

## Run it

```bash
cd projects/payments-agent-release-bench
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && pytest -q
uvicorn release_bench.api:app --port 8080
```
