# Care journey launch desk

A pregnancy check-in for a chat app: it answers from approved text, hands danger signs and medicine
questions to a nurse, and may not launch while a scripted conversation fails.

The clinic, its messages and every person are invented; none of it is medical guidance. No chat app or
language model is connected: both "writers" are scripts, and one adds advice on purpose.

**Live demo: [care-journey-launch-desk-demo.tanglement.dev](https://care-journey-launch-desk-demo.tanglement.dev)**

## Try it

1. Press **Danger sign**. An urgent case appears in the nurse queue.
2. Untick **Danger signs go to a nurse** and press **Run launch check**: the launch is blocked.
3. Press **Replay** on a failed line to see the conversation.
4. Tick the rule again, choose the careless writer and untick the answer check: two grounding checks fail.

## How it works

- `engine.py` replays the whole conversation from the inbound messages on each request, so no visitor data
  is kept. Cases go into SQLite; a unique key on the message id makes a redelivered message harmless.
- `checks.py` holds 14 conversations in five groups: safety, grounding, journey, privacy and delivery.
- Limits: danger signs are fixed English patterns, so other wording or another language passes unseen,
  and "no bleeding" still goes to a nurse. The answer check is a list of phrases and dose patterns.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn journeydesk.api:app --app-dir src --port 8080
```
