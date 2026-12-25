# Claims

"Live" is the deployed address in the README, driven with Chromium through Playwright. "Local" is a copy of the project in a scratch folder, started with `./run.sh serve`, called over HTTP.

- "It shows 15 sent (12 events, 2 re-sent, 1 forged), 12 records written and a p95 of 1100 ms in simulated time." | src/event_gateway/gateway.py:80 | Live, defaults, Send: sent 15, written 12, duplicates 2, rejected 1, p95 1100 ms
- "The circuit breaker trips and 12 events are dead-lettered (set aside undelivered), with a p50 of 2 ms." | src/event_gateway/gateway.py:128 | Live, outage, Send: trips 1, dead-lettered 12, p50 2 ms
- "Untick the breaker and send again: p50 becomes 1090 ms." | src/event_gateway/gateway.py:21 | Live, outage, breaker unticked: p50 1090 ms, trips 0
- "written more than once shows 1, because the CRM saved a record after the gateway had stopped waiting." | src/event_gateway/gateway.py:147 | Live, slow, breaker on, key off: 1 and three side-effect lines for evt_000; key on: 0
- "A forged signature is rejected." | src/event_gateway/gateway.py:115 | Live trace: "evt_011-forged reject: 401 signature mismatch"
- "The signature covers the timestamp and body, not the event id used to spot repeats." | src/event_gateway/signing.py:10 | read the code; repeats are keyed on the envelope id (gateway.py:120)
- "The id is remembered before delivery, so a re-send of a failed event is skipped too." | src/event_gateway/gateway.py:124 | Live, outage: evt_001 parked, its re-send logged "already processed"
- "Each delivery gets up to three tries." | src/event_gateway/gateway.py:21 | Live, outage without breaker: three backoff steps per event
- "With the breaker ticked, four failed calls in a row open it, and later events that pass both checks above are set aside." | src/event_gateway/gateway.py:150 | Local, outage with 40 events: trips 1, dead-lettered 40, p50 2 ms; re-sent and forged events are skipped or rejected first (gateway.py:115-125)
- "In the slow case, some of them did reach the CRM." | src/event_gateway/gateway.py:147 | Live, slow: 2 records written and 12 dead-lettered
- "The patient's message is not sent to the model." | src/event_gateway/orchestrate.py:97 | Local with a stub gateway: captured body held only "Intent: cancel. Draft: ..." for a message with a name in it
- "The limit: the visitor's forwarded network address, if present, goes along as a header." | src/event_gateway/llm.py:36 | Local stub: request carried X-Visitor-Id with the X-Forwarded-For value sent
- "With v2, listed urgent phrases get no drafted reply." | src/event_gateway/orchestrate.py:93 | Local: "I have been bleeding" and "No bleeding, just cancel" gave no reply; live: "chest pain" gave none
- "The limit: v1 lists only "chest pain", "pain in my chest" is not listed, and the name filter can swallow a capitalised symptom, as in "I am Bleeding"." | src/event_gateway/orchestrate.py:37 | Local: all three got a template reply
- "A template stands behind the model." | src/event_gateway/orchestrate.py:95 | Local: no gateway set, unused port (connection refused), stub returning 500 or plain text: template used; stub returning 429 with an empty error, or a JSON list: HTTP 500. Malformed addresses: second reader, llm.py:31,56
- "Rule changes are scored." | src/event_gateway/orchestrate.py:68 | Live, Evaluate: v1 accuracy 0.5, 2 urgent missed; v2 accuracy 1, 0 missed
- "Ten labelled messages are run through v1 and v2." | src/event_gateway/orchestrate.py:21 | counted 10 rows in the live tables
- "The code has a 300 second age limit, but the simulation checks each event against its own timestamp, so it does not come into play." | src/event_gateway/gateway.py:114 | read the code: now is the event's ts

## Not run

- `docker build` of the Dockerfile: not run; the README only names the file.
- Try it steps were run on the live address. `./run.sh setup`, `test` (13 passed) and `serve` were run on a copy with `PORT=8800` to 8802, on Python 3.13, not 3.11.
- `./run.sh lint` reports 14 errors and `./run.sh eval` names a module that does not exist; neither is in the README.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

- Nothing kept that was not tried or read in the code.
