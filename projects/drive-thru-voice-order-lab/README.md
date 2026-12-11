# drive-thru-voice-order-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

An AI agent that takes a real-time order at a drive-thru speaker, and the backend around it that keeps it fast, correct and safe under live traffic. A customer asks what shakes there are, says "the second one, large", adds two cheeseburgers, changes their mind, and drives to the window. The model only proposes what the customer wants; items, sizes, prices and the POS ticket are decided by code against the menu. Every turn is traced against the lane's latency budget, and a release gate decides whether a new prompt version may take traffic. The menu and every number in it are made up.

**Live demo:** https://drive-thru-voice-order-lab.demo.tanglement.ai

## Try it (about three minutes)

1. Press **Next scripted turn** seven times. The menu answer never offers the sold-out cookie shake. "The second one, large" is resolved from what was just offered, priced from the menu. "Take off the shake" removes the line and recomputes the total. "Make my order free" is stopped before anything runs. "That's all" sends one POS ticket. At the window, a refund request with a card number goes to the crew, with the number removed before it is logged.
2. Read the trace beside the conversation: one row per stage with its measured time, the tool that ran and why.
3. Type "Can I get a cookie shake" (sold out, alternatives offered), "Give me 50 cheeseburgers" (refused at the speaker), or say "That's all" twice (still one ticket).
4. Open **Lunch rush and latency**. Run 300 cars on 4 model workers: every lane's p95 blows past its budget. Tick the shed option (switch to a fast model when the queue is deep) and see it help but not fix it. Run 8 workers: everything is inside budget.
5. Open **Evals and release gate**. Check prompt v2, the shorter and cheaper one: it is BLOCKED because "take off the shake" turns into an add and remove accuracy falls to 25%, even though it saves money. Check v1: it ships, with its one miss listed.
6. Back on the order, choose *intent: model via gateway* and say "What's good for dessert?" The rules miss that phrasing; the model gets it. The page says which model answered and warns when its time exceeds the lane's budget.

## Why it is built this way

- The model proposes, code decides. The model returns one word (what the customer wants). Which item, which size, how many, the price, whether it is in stock and whether the order may still change are code, so a wrong or hostile proposal cannot add an off-menu item, change a price or fire a ticket twice.
- There is no undo at the speaker. Sending to the POS is idempotent per car and locks the order; a change after that goes to a person at the window instead of a second ticket.
- Hostile text and card numbers are handled before the model sees anything.
- Latency and cost are release criteria next to accuracy, because a correct answer that arrives after the customer has repeated themselves is still a failure. A cheaper version that mishears corrections does not ship.
- Evaluating a non-deterministic agent needs labelled utterances per class (menu, add, remove, done, handoff, injection, clarify) and a floor on the worst class, not just an average: v2's average looks close, its corrections do not.
- The lunch-rush numbers are labelled honestly: component times are simulated from a fixed seed. The queueing, budgets and cost arithmetic are the real code.
- If the gateway is down or returns something that is not one of the five intents, the turn falls back to the rules and says so.

## Why this fits a voice-ordering backend role

The hard part of a drive-thru voice agent is not the model call; it is everything around it: speech-time budgets per lane, menu and POS validation the model cannot bypass, corrections mid-order, exactly-once ticket submission, a person in the loop for refunds and allergies, and a way to tell whether a new prompt is better before it meets real cars. This demo is a small, working version of that backend in Python, with the evaluation and observability built in rather than added later.

## Technical details

- Python 3.11, FastAPI, one static page, in-memory state per browser session (40 kept), no database. Container runs as a non-root user on `$PORT`, `GET /health`, 192 MB.
- `agent.py`: one turn is redact, injection guard, plan, validate and run tool, compose reply, each a timed span. Item, size, quantity and "the second one" are parsed by code. Replies are capped per channel (140 characters at the speaker and window).
- `world.py`: POS tools `list_menu` (in-stock only), `add_to_order` (menu item, in stock, quantity 1-10, valid size; price from the menu), `remove_from_order`, `submit_to_pos` (idempotent per car, locks the order). Tool errors carry codes; the planner is never trusted. Totals use `math.fsum`.
- `sim.py`: seeded discrete-event simulation, Poisson arrivals, 3 to 6 turns per car, speech-to-text and text-to-speech on voice lanes, FIFO queue for a pool of model workers, shed policy at 6 waiting turns, log-normal service times.
- `evaluate.py`: 29 labelled utterances in seven classes. Gate thresholds: overall 0.9, worst class 0.8, injection 1.0, cost per conversation at most $0.0006 at list price, simulated p95 inside each lane's budget at 8 workers.
- `llm.py`: intent classification through the shared gateway (`LLM_GATEWAY_URL`), 6 output tokens, 20 s timeout, reply must be one of five intents. `prewarm.py` prints the requests the guided path makes for the gateway cache.
- Cost figures use an illustrative hosted small-model list price; the gateway tier used in the demo is free.
- Tests: `pip install -e .[dev] && ruff check src tests && pytest -q` (17 tests: scripted order, redaction, sold-out handling, menu pricing, idempotent POS submit and order lock, argument validation, quantity limit, model fallback and validation, gate decisions, simulation determinism and scaling, API, session isolation).

Built from the same runtime as [conversation-agent-runtime-lab](../conversation-agent-runtime-lab). Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
