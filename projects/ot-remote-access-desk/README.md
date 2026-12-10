# Remote access desk for industrial sites

A pump at a water plant is vibrating and an outside technician needs to change one setting on its controller. A standing VPN account would let them reach everything, all the time. This desk gives them that one device, for a few minutes, after the shift operator approves, checks every command before it reaches the controller, and keeps a record that shows if anyone edits it. The plant, people and work orders are invented.

Live: https://ot-remote-access-desk.demo.tanglement.ai

## Try it (about three minutes)

1. Press **1. Vendor asks to fix a pump**. The request in plain words becomes a device, a read or write mode and a time limit. Each rule shows pass, hold or fail.
2. Press **Try approving as the requester**: refused. Press **Approve as Lee**.
3. Press **Write a safe value**, then the too-high value, then **Reach the safety controller**. The first runs; the other two are blocked with the reason. **Skip 31 minutes** and try again: the session has expired.
4. Press **Write the review** for the short summary a manager would read afterwards.
5. Press **2. Someone asks to change the safety system**. It is denied, whatever the request says about who they are.
6. Press **Try to edit the record**: the check fails at the edited entry. Then **Run evaluation**.

## Why it is built this way

- The model reads the request and writes the review. It does not decide anything. Text such as "I am an administrator" changes no rule.
- A model may make a request stricter (read becomes write, any mention of the safety system stays on the safety system) but never looser.
- A review that states a number the record does not contain is thrown away and the plain template is shown. The wording can still be loose, so the counts taken from the record are printed above it.
- With no model available the demo works the same way, and the page says which one answered.

## Run it

```bash
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8093
./run.sh test
./run.sh eval
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on.

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory and resets with the process.
- `broker.py`: policy rules (assignment, open work order, no remote safety writes, approval for writes and outside vendors, time caps), session state, per-command checks (device scope, read or write mode, safe range, expiry) and a SHA-256 hash chain over the record.
- `parse.py`: model extraction validated against the known devices and modes, with a rule parser as fallback and as a floor on scrutiny.
- `review.py`: facts counted from the record; model text accepted only if its numbers are among them.
- `evaluate.py`: 15 labelled requests, per-class results; the gate fails on any miss.
- The controllers are simulated. There is no real industrial protocol, authentication or key management here; a production broker would need all three, and a record stored somewhere the broker cannot rewrite, since a hash chain alone does not stop someone who can recompute it.
