# detection-blind-spot-watch

![Detection blind spot watch: lost events, blind detections and a gated rule fix](docs/screenshot.png)

A detection that never fires because its event was dropped looks exactly like a quiet night. This app counts every event from sensor to rule across three managed customers, shows which ATT&CK detections are blind for whom, and turns an analyst's escalation into a rule change that cannot ship if it would hide an attack.

Live: https://detection-blind-spot-watch.demo.tanglement.ai

All customers, users, hosts and events are invented.

## What to try (about three minutes)

1. Read the top row. Events have been lost, three detections are blind and no real attack is alerting. The only pages the SOC gets are false ones.
2. In the **event ledger**, press the three repair buttons one at a time: a range dropped by the queue, a renamed field that sent events to the dead-letter store, and a connector that went quiet. Each repair turns a coverage square green and an attack appears in the alert list.
3. Under **SOC escalation**, press **Ignore anything named vaultsync.exe**. Blocked: an attacker who renames their tool would walk straight through. **Ignore anything signed by Vaultsync Ltd** is blocked too.
4. Press **Ask a model to propose the fix**. The proposal goes through the same regression suite. If it fails, the page says so and shows a template.
5. **Run in shadow**, read the per-customer effect, then **Approve and ship**. The false pages disappear and all three attacks still alert.

## Why it is built this way

- **Loss is counted, not assumed.** Every event has a sequence number and each sensor reports the last one it sent, so sent always equals parsed plus dead-lettered plus missing.
- **Coverage depends on data.** A rule counts for a customer only while the feed it reads is complete.
- **The SOC is the customer.** The work starts from their escalation and ends with fewer pages.
- **The model proposes, code decides, a person ships.** Tests, replay, shadow run, approval, in that order.

## Limits

One synthetic day, three detections, three injected faults. Repairs are simulated, matching is exact rather than a query language, state is in memory.

## Technical details

Python 3.11 and FastAPI, no database. `pipeline.py` delivers events with the faults and builds the ledger, `rules.py` holds the detections, their regression events and the coverage view, `tuning.py` runs the gate. The model is reached through a shared gateway set by `LLM_GATEWAY_URL`; without it every path still works and is labelled as a template.

```
pip install -e ".[dev]"
ruff check src tests && pytest -q
uvicorn blindspot.api:app --reload
```
