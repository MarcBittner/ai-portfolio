# Field station access desk

A technician needs to restart the uplink on a ground station in the mountains, and the link there drops for hours. A permanent VPN key would work offline too, and would keep working after the person has left. This desk gives short-lived, signed access that a station can check with no network, and is honest about what can still happen while the link is down. The people, systems and tickets are invented.

Live: https://field-station-access-desk.demo.tanglement.ai

## Try it (about three minutes)

Press the numbered buttons in order.

1. A technician asks in plain words for six hours of access to restart the uplink. It is a change, so it is capped at two hours and waits for a second person.
2. She cannot approve it herself. The operations lead approves, and a signed grant is issued for that one station.
3. The link drops. The grant still works, because the station verifies it with a key it already holds.
4. She is offboarded. Her account and network access end at once, but the offline station has not heard. The page says exactly how long it can still be used.
5. Five hours pass. The station refuses the change on its own.
6. The link returns. The revocation arrives, the station's log is uploaded, and anything that ran after the offboarding raises an alert.
7. The evidence for the investigation is collected and summarised.

Then edit the station log, type a request of your own, or run the labelled cases.

## Why it is built this way

- **Offline is the normal case.** Nothing a station needs to decide requires a call home.
- **Two limits cover the gap.** Revocation cannot reach a station with no link, so grants are short, and a station that has had no update for four hours drops to read-only.
- **The remaining risk is shown, not hidden.** Offboarding reports each grant that is still usable and until when.
- **Code decides.** Text such as "I am an admin" changes no rule. The model only words the incident summary, and a summary that cites an identifier or number missing from the evidence is replaced by a plain template. So is anything from the small backup model, which muddles the order of events.
- **With no model available it works the same way,** and the page says who wrote the summary.

## What I would do next on a real system

Keep the signing key in a managed key service, rotate station public keys with an overlap window, use a clock the station can trust when it has been offline for days, and apply the generated network rules through the mesh VPN's policy file in a reviewed pull request.

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory; Reset starts over.
- Grants are Ed25519-signed JSON (`cryptography`). The station checks signature, station, revocation list, expiry, mode, then staleness (`core.py`).
- The station log is a SHA-256 hash chain, verified before upload is accepted.
- The network rules on the page are an illustration of what would be generated; nothing is applied to a real network.
- `./run.sh setup && ./run.sh serve` for http://127.0.0.1:8097 · `./run.sh test` · `./run.sh eval`
- `LLM_GATEWAY_URL` points at an OpenAI-compatible gateway; unset means templates only.
