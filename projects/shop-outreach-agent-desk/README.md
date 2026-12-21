# shop-outreach-agent-desk

Home-service shops (HVAC, plumbing, electrical) lose revenue when customers are never reminded, estimates go cold and a text goes wrong. This demo shows three pieces of an outreach system for those shops, with made-up data:

1. **A texting agent** that holds a short conversation, books a visit, and hands the customer to a person when it should: a gas smell, a billing dispute, a price question, or two replies in a row it could not understand. "Stop" always wins.
2. **A who-to-contact list** that says for every customer whether to text, wait or skip, and gives a plain-language reason. Sliders change the rules; a Pause button overrides one customer.
3. **A cleaner for messy exports** from the shop's own software: odd phone formats, mixed date formats, doubled customers, "do not text" buried in notes. Bad rows are rejected with the reason instead of silently dropped.

**Live:** https://shop-outreach-agent-desk-demo.tanglement.ai

## Try it in three minutes

1. Agent: click **yes**, then type `tuesday 1pm`. The booking is confirmed. Restart and click **gas smell**: it hands off with the reason.
2. Decisions: drag *Maintenance every* to 36 months and watch Dana move from "contact" to "wait until". Pause Sam. Note Omar is skipped for too many recent texts.
3. Cleaner: click **Clean it**. Row 3 merges into row 2, row 6 is rejected for a bad phone and a date that does not exist, and Marta is flagged do-not-text.

## Why it is built this way

- **The policy is separate from the wording.** What action to take and when to bring in a person is plain code with tests. A language model can write the message inside those limits and cannot override them. The agent in this demo is the policy only; no model is called, and the page says so.
- **Every decision explains itself.** The office can read why a customer was or was not contacted, and fix the rule instead of the row.
- **Reject loudly.** A row that cannot be trusted is listed with its reason; it is never guessed.

## Run it

```bash
cd projects/shop-outreach-agent-desk
pip install -e ".[dev]"
pytest -q
uvicorn outreach_desk.api:app --port 8080
```

## Technical details

Python 3.11, FastAPI, pydantic v2, no database (state is held by the caller; the agent state travels with each request). The decision date is fixed at 2026-01-15 so the sample is stable. Phones are normalised to E.164 (+1, 10 digits); dates accept ISO, US slash and month-name forms.
