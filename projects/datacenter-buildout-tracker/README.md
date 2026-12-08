# datacenter-buildout-tracker

A build-out tracker for three data-centre sites. It answers the questions a build lead gets asked every week: which site will not be ready in time and why, which site cannot lose a power feed, which rack has too little uplink, and what do we change first. It reads a vendor and remote-hands status feed, proposes fixes, and applies none of them without approval.

**Live:** https://datacenter-buildout-tracker.demo.tanglement.ai (synthetic sites, nothing real)

## Try it in three minutes

1. Open the page. Three sites are preloaded. Frankfurt is 6 days late: its optics order was re-dated by the vendor. Singapore is over its power limit by 2 kW and has one carrier. One Ashburn rack is oversubscribed 5:1.
2. Open **Status feed** and press **Read the status feed**. Nine vendor and remote-hands messages are labelled (delay, damage, ok, info). The page says who labelled them. The order numbers, dates and day counts come from code, and the Sites tab already shows their effect.
3. Press **Analyze**. Five problems appear with the numbers behind them, and five changes are proposed.
4. Read a change: the diff and the blast radius (racks, hosts, cores and dollars it touches).
5. Press **Apply** on a change straight away. It is refused: nothing is applied without approval. Press **Approve**, then **Apply**. The audit log records both, and the finding goes away.
6. Press **Try an oversized change**. It re-sources every open purchase order at once. The gate blocks it and says why, and Approve is refused.
7. Open **Weekly brief** and draft it. The tables are computed. A model writes the summary and next actions, and the page shows a plain template instead if the model's text cites a number or site the code did not compute.
8. Open **Eval** to see the tracker scored against a hand-labelled answer key, with a floor on every row.

## Why it is built this way

- Code decides, the model narrates. Rack-ready dates, power headroom, oversubscription and blast radius are arithmetic, tested to the digit. The model labels feed messages and drafts prose, and its output is checked before it is used.
- A change is a proposal. It has a diff, a blast-radius check, an approval step and an audit entry. The apply step is a simulation.
- Each fix is the smallest one that clears its problem: the planner re-sources only the order on the critical path, defers only the lowest-priority rack that restores the power margin, and adds only the uplinks that bring a rack to 3:1.
- The eval is honest about one disagreement: message 9 says crates "reached the dock two weeks later than quoted", the keyword rules call it info, the key says delay. A model label can fix that, and the page then says the message gives no date to apply and needs a person.

## Run it

```
pip install -e ".[dev]"
pytest -q
python -m buildout.evalrun          # offline eval, exits 1 below the floors
uvicorn buildout.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it the feed labels come from keyword rules and the brief from a deterministic template.

## Technical details

- Python 3.11, FastAPI, a single static page. State is per browser session, in memory, and capped at 200 sessions.
- Schedule: a site is rack-ready 12 days after its last purchase order arrives (receive 3, rack 4, burn-in 5). Status date is fixed at 2026-02-24 so numbers reproduce.
- Power: the load of phase-1 racks must stay under 80% of one feed, so the other feed can carry the site if one is lost.
- Network: oversubscription is hosts x host Gb/s over uplinks x 100 Gb/s, limit 3:1. Adding uplinks needs free spine ports.
- Carriers: at least 2 per site. A second cross-connect has a 30-day lead.
- Burn-in: a host is stuck when it has been in burn-in over 5 days with 3 or more failures; the fix is an RMA.
- Gate: at most 3 racks, 20% of fleet cores and 15% of open purchase-order value in one change.
- Feed (`feed.py`): regular expressions pull order ids, ISO dates and "within N days"; the label picks which of those applies. A model answer is used only if it is exactly one valid label per message.
- Grounding check (`brief.py`): every number in the model's text must appear in the facts given to it, every site id must exist, and it may not call the build on schedule while a site is late.
- LLM: the shared gateway's `/v1/chat/completions`, with the visitor's address passed through. The tier that answered is shown in the page. The gateway's offline tier is treated as no answer.
- Container: non-root, listens on `$PORT`, `GET /health`, 256 MB.
- All data and the answer key are synthetic. Real use means replacing `data.py:seed` with reads from an inventory service and a purchasing system.
