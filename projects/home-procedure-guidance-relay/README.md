# home-procedure-guidance-relay

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The backend of a remotely guided at-home procedure: a clinician talks a patient through a six-step self-injection while a wearable headset and a phone report back, in real time. This demo is the part between the devices: session setup, signed device tokens, a WebSocket relay that decides who may say what, a hash-chained audit log, and a replay that rebuilds the session from the log alone.

Synthetic data: a made-up procedure and made-up readings; no patient data.

## Try this (about 2 minutes)

1. Press **Run the guided scenario**. It opens a session, connects a clinician console and a headset, sends six steps, and has the headset report angle, depth and hold time. One reading (angle 72) is out of range: the clinician console raises an alert and a guidance message goes back. Finally the headset tries to send guidance of its own: refused, and the refusal is logged.
2. Press **Verify log**: the chain is intact. Press **Tamper with event 3** (rewrites a stored row without re-hashing, as someone with database access would), then **Verify log** again: broken at event 3.
3. Press **Replay from log**: step reached, guidance and telemetry counts, out-of-range readings and refusals, rebuilt from stored events only.
4. Use the buttons on each side to send your own steps, guidance or telemetry.

## Why it is built this way

- **Devices are untrusted until proven otherwise.** Each connection carries a short-lived HMAC-signed token naming the session, role and device. Wrong session, expired, edited or malformed tokens are closed with 4401 before any message is read.
- **Roles decide message types.** A clinician sends steps and guidance; a headset or phone sends telemetry and acknowledgements. A headset sending guidance is refused, not dropped: the refusal goes back to the sender and into the log.
- **Code decides the alerts.** Out-of-range telemetry is checked against fixed limits; no model is involved in a safety signal.
- **The log is evidence.** Every accepted or refused message is appended with a hash that covers the previous one, so an edit or a deleted row is found at the first bad event.
- **Stateless where it counts.** Tokens verify with a shared secret, so any replica can accept a connection. Session state is in the log, so a reconnecting device and the replay read the same source.

What it does not do: stream video or XR frames, talk to real hardware, or hold patient data. The WebSocket fan-out is in-process, so one instance serves a session; a second replica needs a shared pub/sub channel in place of `hub.py`. The demo-tamper endpoint exists only to show detection.

## Run locally

```bash
cd projects/home-procedure-guidance-relay
./run.sh setup
./run.sh serve   # http://127.0.0.1:8079
./run.sh test
```

Set `RELAY_SECRET` (token signing) and `RELAY_DB` (a SQLite path; default is in memory).

## Technical details

- FastAPI with native WebSockets (`/ws/{session}?token=...`), pydantic, SQLite via the standard library, no other services. Image `python:3.11-slim`, non-root, `$PORT`, `GET /health`.
- Endpoints: `POST /api/sessions`, `POST /api/sessions/{id}/tokens/{role}`, `GET /api/sessions/{id}/events|verify|replay`, `POST /api/sessions/{id}/demo-tamper/{seq}`.
- Token: `base64url(json{s,r,d,e}).base64url(HMAC-SHA256)`, compared in constant time; default 15 minutes.
- Audit row hash: SHA-256 over `[prev, session, seq, ts, role, device, kind, payload, outcome]` as canonical JSON; genesis is 64 zeros.
- Limits: 200 open sessions per process, guidance text 280 characters.
- Tests cover token failure modes, role and range policy, chain edit and gap detection, the two-socket relay with refusal and replay, and bad-token closes.
