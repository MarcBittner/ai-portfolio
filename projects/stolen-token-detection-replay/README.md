# stolen-token-detection-replay

A session token is stolen and used from somewhere else. This page replays that day across identity, cloud and build logs, catches it with detections written as tested code, and revokes the token only after an analyst approves.

**Live:** https://stolen-token-detection-replay.demo.tanglement.ai · every user, network, key and event is invented.

![The replayed day, a blocked tuning change and a triaged session](docs/screenshot.png)

## Try this (about three minutes)

1. The page opens on the replayed day: every attack event is caught, along with several false alerts from the company VPN and a phone network.
2. Under **Cut the noise**, press **Ignore sessions that passed MFA**. It is blocked: a stolen token already passed MFA, so the attack would disappear.
3. Press **Only alert on hosting providers**. Blocked too: the second thief used a residential proxy.
4. Press **Ignore the company VPN when the device is managed**, then **Merge**. Do the same with the mobile carrier change. The noise is gone and every attack still alerts.
5. Press **dana.kim**. A model writes the triage note; code checks it. Press **Attacker: use the token again** (it works), then **Approve and revoke**, then try the token again (HTTP 401).
6. Tick **Cloud audit logs stop arriving** to see which detections go blind.

## Why it is built this way

- **A detection is a file with its tests.** Each has a `rule()` function, a `title()`, test events, and a plain statement of what it covers and what it misses.
- **Tuning is gated like any code change.** It merges only if the tests pass, no attack event stops alerting and false alerts go down.
- **The model writes, code decides.** Verdict, evidence ids and response actions come from code. A model note that disagrees is rejected and shown as rejected.
- **A person approves the response.** Revoking the session, disabling the new key and rotating the secret happen only on approval, and are written to an audit log.
- **Missing logs are stated.** A quiet rule with no data is not a clean result.

## Limits

Thirteen synthetic events, three detections, a fixed list of tuning changes. The revoke is simulated. State is in memory.

## Technical details

Python 3.11, FastAPI, one static page. Detections live in `src/tokenreplay/detections/`; the replay and merge gate in `engine.py`; the checked model note in `triage.py`. The model is reached through a shared gateway (`LLM_GATEWAY_URL`); without it a rule-based note is used and labelled.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn tokenreplay.api:app --app-dir src --port 8080
```
