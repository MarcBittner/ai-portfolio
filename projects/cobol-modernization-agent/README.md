# cobol-modernization-agent

An agent that rewrites old COBOL business rules in Python, and a gate that will not take its word for it.

Live: https://cobol-modernization-agent.demo.tanglement.ai (synthetic programs, no sign-in)

## What it shows

Modernizing an old system is mostly a question of trust: does the new code do what the old code did, including the things nobody wrote down? Here a model reads the legacy program and drafts the rewrite. The old program is then run side by side with the draft on inputs placed at every threshold. A draft that differs by one cent is sent back once with the failing inputs. If it still differs, a plain translator takes over and the page says so. Nothing is released until a person approves it.

## Try it (about three minutes)

1. Pick a program and press **Run the agent**. Read the rules, each tied to a source line, then the agent's steps and every attempt with its verdict. Press **Approve this rewrite**.
2. Under **Review AI-written code**, press **Check this code**. The sample rounds where COBOL cuts off; the table shows the inputs and the cent of difference. Try the other samples: an off-by-one, a dropped rule, a float used for money, a call that should never be there.
3. See the roadmap (lowest money risk first, with a rollback per slice) and the eval table.

## Why it is built this way

- The rules, the verdict and the roadmap order come from code. The model explains and drafts.
- Parity is measured by running both programs, not by asking a model whether they look alike.
- Generated code is checked against a short list of allowed constructs before it is ever run.
- The same three tools are offered over the Model Context Protocol, so a coding assistant can use the gate.

## Run it

```bash
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8091
./run.sh test && ./run.sh eval
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to switch the model on.

## Technical details

- **Workflow:** a LangGraph `StateGraph`: comprehend, draft, gate, one repair round or the deterministic translator, propose, then an interrupt before release. State is held by an in-memory checkpointer (last 100 runs).
- **Time limit:** a run spends at most about 90 seconds waiting on the model, then goes on without it and says so.
- **Legacy side:** `cobol.py` interprets a small subset (PIC, COMPUTE, MOVE, ADD, SUBTRACT GIVING, nested IF) with COBOL storage rules: extra decimals are cut unless `ROUNDED`.
- **Cases:** every constant an input is compared with, one step below and above, plus a few awkward values; at most 240 per program. This is boundary testing, not a proof.
- **Sandbox:** AST allowlist (no loops, imports other than `decimal`, or attributes other than `quantize`), numbers become `Decimal`, text cannot be concatenated, no builtins besides `min` and `max`.
- **MCP:** `POST /mcp`, stateless JSON-RPC with `initialize`, `tools/list`, `tools/call`.
- **Limits:** the COBOL subset covers these samples only: no files, copybooks, tables or `PERFORM`. Roadmap risk scores are sample data.
