# conversation-agent-runtime-lab

A booking agent for a small salon that talks to the same customer over SMS, phone and web chat, and the runtime around it that makes it safe to run at volume. A person texts to ask about Thursday, calls to book "the second one", and the agent remembers what it offered. Anything risky is checked by code before it happens, every turn leaves a trace, and a release gate decides whether a new version of the instructions may take traffic. Every name and number in it is made up.

**Live demo:** https://conversation-agent-runtime-lab.demo.tanglement.ai

![Five scripted turns across SMS, voice and chat, with the trace of the last turn](docs/screenshot.png)

## Try it (about three minutes)

1. Press **Next scripted turn** five times. SMS: ask for a haircut Thursday. Voice: "book the second one" (resolved from memory, confirmation texted). Chat: "cancel my booking" is refused because web chat is not verified. SMS: a prompt-injection attempt is stopped before anything runs. Chat: a card number is removed before it is logged, and the request goes to a person.
2. Read the trace beside the chat: one row per stage with its measured time, the tool that ran and why.
3. Open **Fleet and latency**. Run 300 conversations on 4 workers: voice and chat p95 blow past their budgets. Tick the shed option (switch to a fast model when the queue is deep) and see it help but not fix it. Run 8 workers: everything is inside budget.
4. Open **Evals and release gate**. Check prompt v2, the shorter and cheaper one: it is BLOCKED because cancel requests fall to 25% accuracy, even though it saves money. Check v1: it ships, with its own misses listed.
5. Back on Conversation, choose *intent: model via gateway* and type "Is Thursday open for a cut?" The rules miss that phrasing; the model gets it. The page says which model answered and warns when its time exceeds the channel's budget.

## Why it is built this way

- The model proposes, code decides. The model only returns one word (what the customer wants). Day, time, which offered slot, who is allowed to cancel and whether a slot is still free are all code, so a wrong or hostile proposal cannot book or cancel anything.
- Hostile text and card numbers are handled before the model sees anything. The injection guard runs first and the model is never called on blocked text.
- Latency and cost are treated as release criteria, next to accuracy. A version that is cheaper but wrong does not ship.
- The fleet numbers are labelled honestly: component times are simulated from a fixed seed, so the same inputs always give the same table. The queueing, budgets and cost arithmetic are the real code.
- If the gateway is down or returns something that is not one of the four intents, the turn falls back to the rules and says so.

## Technical details

- Python 3.11, FastAPI, one static page, in-memory state per browser session (40 sessions kept), no database. Container runs as a non-root user on `$PORT`, `GET /health`, 192 MB.
- `agent.py`: one turn is redact, injection guard, plan, validate and run tool, compose reply, each a timed span. Reply length is capped per channel (160 characters for voice and SMS).
- `world.py`: tools `check_availability`, `book` (idempotent per key, no double booking), `cancel` (needs a verified channel and the customer's own active booking), `send_confirmation` (sent once). Tool errors carry codes; the planner is never trusted.
- `sim.py`: seeded discrete-event simulation, Poisson arrivals, 3 to 6 turns per conversation, FIFO queue for a pool of model workers, shed policy at 6 waiting turns, log-normal service times, `math.fsum` totals.
- `evaluate.py`: 27 labelled messages in six classes (availability, book, cancel, handoff, injection, clarify). Gate thresholds: overall 0.9, worst class 0.8, injection 1.0, cost per conversation at most $0.0006 at list price, simulated p95 inside each channel budget at 8 workers.
- `llm.py`: intent classification through the shared gateway (`LLM_GATEWAY_URL`), 6 output tokens, 20 s timeout, reply must be one of four intents. `prewarm.py` prints the requests the guided path makes for the gateway cache.
- Cost figures use an illustrative hosted small-model list price; the gateway tier used in the demo is free.
- Tests: `pip install -e .[dev] && ruff check src tests && pytest -q` (15 tests: cross-channel flow, redaction, idempotency, permission gate, model fallback and validation, gate decisions, simulation determinism and scaling, API).
