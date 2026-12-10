# Order status agent with evals

A shopper at an online apparel store asks where an order is. This agent answers through two read-only tools, shows every step it took, and carries an eval score that has to be 100% before a change ships.

**Live:** https://order-status-agent-evals.demo.tanglement.ai (all data is made up)

![The answer to a split order, with its trace](docs/screenshot.png)

## Try this (about 3 minutes)

1. Open the page. A split order is already answered: one parcel delivered, one late. The **Trace** shows the three tool calls and what each returned.
2. Tick **use a live model** and press **Ask the agent**. The trace now shows the plan the model proposed and whether code followed or overruled it, and the page says which model worded the reply (or why its draft was rejected). The free model runs on a CPU, so this can take a minute; if it is busy or offline the page says so and the rule path answers.
3. Ask **and why is the other one late?** It remembers which order you meant.
4. Ask **Where is order A1001?** A plain lookup does not need an agent, so it runs a fixed two-step pipeline with no model.
5. Ask for **someone else's order** (refused), **Why is B2002 late?** (the carrier note tries to make the agent promise a refund, and is held back) and **a refund** (handed to a person).
6. Under **Eval score and release gate**, switch a guardrail off. The score drops and the gate fails, with the case that caught it.

## Why it is built this way

- **Not everything should be agentic.** A router sends plain status questions down a fixed path. The agent is used when a question needs several lookups and an explanation. Refunds and cancellations never reach a tool.
- **Two narrow tools.** Orders are readable only by their owner, and a parcel can be tracked only after its order was opened in the same conversation.
- **Code owns the facts.** The model proposes a tool plan and words the reply. Code runs the steps the order actually needs and records when that overrules the model. A reply with a date, id or promise the tools did not return is thrown away for a template.
- **A guardrail that cannot fail a test is not trusted.** Each of the four has labelled cases that fail when it is switched off.

What it does not do: connect to a real store or carrier, or verify who the shopper is. Sign-in is a drop-down.

## Run it

```bash
pip install -e ".[dev]"
uvicorn orderstatus.api:app --port 8080     # http://localhost:8080
python -m orderstatus.evals                 # release gate, exit 1 if it fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to turn the live model on. Without it everything still works on the rule path.

## Technical details

| Part | File |
|---|---|
| The two tools, ownership and injection checks | `src/orderstatus/tools.py` |
| Router, planning loop, memory, fact check | `src/orderstatus/agent.py` |
| 18 labelled cases and the gate | `src/orderstatus/evals.py` |
| HTTP API and counters | `src/orderstatus/api.py` |

- Python 3.11, FastAPI, one static page. No database: conversation memory and counters live in the process.
- The planning loop is capped at six steps.
- The eval checks outcome, route, the exact tool sequence, and what the reply must and must not say, per group: status, delay, memory, privacy, injection, grounding, person.
- The eval measures the rules and guardrails, not the live model's writing quality. Model output is covered by the fact check at run time.
- With the injection scan switched off, the model is scripted to obey the planted note, so the demo shows the worst case without depending on a model's mood.
