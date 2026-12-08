# site-alarm-ticket-triage

An alarm desk for a network of remotely operated data centers. Five sites raise alarms at once: a UPS drops to battery, a gateway goes silent, a door is forced, a badge reader flaps. The desk reads the message queue, groups the alarms into root causes, opens one ticket per cause with an SLA clock, and drafts the ticket text for the on-call engineer.

**Live:** https://site-alarm-ticket-triage.demo.tanglement.ai. All sites, equipment and alarms are synthetic and fictional.

## Try this (about 3 minutes)

1. Press **1. Replay the storm**. The queue delivers about 55 messages: some are redelivered duplicates, two are malformed and go to a dead-letter list. What is left, 48 alarms, becomes 9 tickets.
2. Press **2. Open the Ashburn power ticket**. One UPS fault explains the PDU undervoltage, the hot rack and a silent sensor. Five alarms, one ticket, raised to P1 because a rack is heating up. The tree shows which alarm is the root and which are consequences.
3. Press **3. Draft its text with AI**. A model adds one plain sentence to the ticket text. The page says which model answered, and says so when its text was thrown away because it named other equipment or invented a number.
4. Press **4. Planned test at Dallas**. A UPS battery test is inside a change window, so its three alarms open no ticket. A door forced open in the same window still does, at P1: security alarms are never suppressed.
5. Press **5. Let 30 minutes pass**. Unacknowledged tickets past their SLA page their on-call lead once. Acknowledge a ticket first and it is left alone.
6. Press **6. Show the eval**: 8 generated storms scored against known root causes, and the cases it gets wrong.

You can also edit the alarm lines in the box and press **Replay this feed**.

## Why it is built this way

- **The code decides what the root cause is; the model only adds one sentence to the ticket.** Grouping uses the site's dependency tree (UPS feeds PDUs feed racks; a gateway carries its sensors) and a 10-minute causal window. A model never chooses the root cause or the priority.
- **Model text is checked.** Code writes the facts line and the routing line; the model adds one sentence between them, kept only if it mentions no other equipment and adds no number the facts do not contain. Otherwise the template text is shown and the page says why.
- **Delivery is at-least-once, so ingestion is idempotent.** Re-sending the storm opens no second ticket. Bad messages are kept with the reason instead of vanishing.
- **Safety floors.** A door forced open cannot be suppressed by a maintenance window. Every state change is written to a hash-chained audit log.
- **It shows its misses.** A child alarm that arrives after the causal window opens its own ticket. The eval reports that case rather than hiding it.

## Run it locally

```bash
cd projects/site-alarm-ticket-triage
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

Set `LLM_GATEWAY_URL` to use the shared model gateway; without it the page runs on template text.

## Technical details

- Python 3.11, FastAPI, vanilla JS page. No database: tickets live in memory per browser session (`x-session` header, 200 sessions kept), which matches the Oracle contract of a read-only container.
- `ingest.py`: JSON bodies validated against the site topology; duplicates by alarm id; dead-letter list capped at 500 lines per replay. Models the shape of an SQS consumer with a redrive queue without needing AWS.
- `correlate.py`: repeats within 120 s merge into one event; maintenance windows cover the named equipment and everything below it; the root is the topmost alarmed ancestor within 600 s; priority = base for the alarm type, one level up for a downstream temperature alarm, one level up for five or more dependents.
- `tickets.py`: SLA deadlines by priority (15 / 60 / 240 / 1440 min), one escalation per ticket, SHA-256 chained audit records.
- `evaluate.py`: 4 seeds x 2 variants, ground truth emitted by the generator. Gate: no missed forced-door ticket, no two unrelated roots merged, at least 70 % fewer tickets than one per alarm, every clean variant exact. In the late-child variant the late alarm opens its own ticket in 4 of 4 cases (reported, not gated).
- LLM: `POST {LLM_GATEWAY_URL}/v1/chat/completions` with `max_tokens` 60; the answer tier and label are shown on the page.
- Container: `Dockerfile`, `$PORT`, `GET /health`, 256 MB.
