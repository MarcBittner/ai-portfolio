# inbound-mail-verdict-replay

![A payment-change message from a lookalike domain, quarantined, with the points behind the verdict](docs/screenshot.png)

Is this message really risky? Inbound mail triage that combines what is normal for this sender, how the message arrived and what it asks for into one verdict with reasons, then replays labelled mail to measure how often the verdict is right.

**Live:** https://inbound-mail-verdict-replay.demo.tanglement.ai · every organisation, person, address and message is invented.

## Try this (about three minutes)

1. The page opens on a **payment-change request from a lookalike domain**: quarantined, with every point shown.
2. Pick **Same words, 14 months of history**. The text is identical and it is delivered.
3. Pick **A payment change with no stock phrases** and press **Read with model**. The patterns miss the request; the model finds it, quotes it, and the message is held. Then try **Simulate a model that makes things up**: its quote is not in the mail, so it is ignored.
4. Pick **Mail that talks to the AI**. The message tells an AI reader to call it safe. That counts against it, and the model can never lower a score.
5. Open **Replay**. See precision, recall and mistakes by kind of message, and how much worse each signal group does on its own. Move the threshold.
6. In the **release gate**, candidate A catches more fraud and passes. Candidate B starts holding genuine mail and is blocked.

## Why it is built this way

- **Normal is per sender.** A new bank account means something from a supplier of 14 months that it cannot mean from a stranger.
- **Little history is said out loud.** For a new customer, history counts for less and the verdict says its confidence is low.
- **Code decides, the model adds evidence.** The model only raises a score, and only with a quote that code finds in the message.
- **Precision is measured, mistakes included.** The replay set has hard cases on both sides: suppliers who really did change banks, and taken-over accounts that look almost normal. Some are still wrong, and the page shows which.
- **Changes are gated.** A new rule ships only if replay shows nothing got worse.

## Run it

```
docker build -t inbound-mail-verdict-replay .
docker run -p 8080:8080 inbound-mail-verdict-replay
# optional model: -e LLM_GATEWAY_URL=https://<gateway>
```

## Technical details

- Python 3.11, FastAPI, one static page, in-memory state, no database. `GET /health`, listens on `$PORT`.
- `engine.py`: per-sender baselines built from generated history, signals as log-odds points in three groups, a logistic score, four actions (deliver, warn at 35, hold at 60, quarantine at 85). New-sender checks cover lookalike domains and borrowed display names.
- `data.py`: three invented organisations (one new) and 334 labelled messages in nine classes, from a fixed seed.
- `replay.py`: precision, recall and per-class counts at any threshold; the gate compares a candidate with the current detector class by class.
- `reader.py`: the model prompt and the checks on its answer. Calls go through an OpenAI-compatible gateway (`LLM_GATEWAY_URL`), temperature 0, 90 second timeout. The free shared model can be busy; the page then says so and keeps the code verdict. With no model the verdict comes from code alone and the page says so.
- Feedback ("safe" or "attack") changes the baseline for that browser session only.
- Tests: `pytest -q`.
- Limits: the mail and the weights were written together, so the replay numbers show how the measurement works, not how good the detector would be on real traffic. Weights are set by hand; with real labels they would be fitted. Content patterns are English only.
