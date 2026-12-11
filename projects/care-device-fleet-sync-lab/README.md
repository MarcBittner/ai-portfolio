# care-device-fleet-sync-lab

The cloud side of an in-home health monitoring fleet. Sensors sit in residents' bathrooms in senior living communities, on Wi-Fi the platform team does not control. This lab simulates 120 of them in five communities on good, thin and flaky networks. You queue a release or config change in the cloud, take a community's network down, bring it back, and watch what the platform does: queued commands drain in order when each network returns, readings a sensor recorded while offline are replayed to the cloud, a command is never applied twice, and every failure is grouped by its root cause instead of listed one sensor at a time.

**Live:** https://care-device-fleet-sync-lab.demo.tanglement.ai (free tier, first load can take about 30 s; synthetic, seeded fleet; no real devices, residents or health data)

## What to try (about three minutes)

1. Choose **set_capture_profile**, target **all**, and press **Queue command**. Press **Tick +5**: online sensors acknowledge, the rest keep the command waiting.
2. Press **Take network down** on `bayview`, queue **rotate_access_policy** to `all` with **valid for 60 ticks**, and press **Tick +20**. The `bayview` backlog grows and nothing is lost. (Leave the default 12 and the offline sensors dead-letter it as `ttl_expired` instead.)
3. Press **Restore network** on `bayview`, then **Tick +20**. The backlog drains and "Offline readings replayed" rises as sensors upload what they recorded while the network was down.
4. Read **Failures grouped by root cause**: network drops after the sensor ran the command but before the ack arrived, device credentials that expired while offline, firmware too old for the command, and commands that outlived their validity window.
5. Untick **idempotent delivery**, repeat steps 1 and 4, and watch "Applied twice" go above zero on flaky networks. With the box ticked it stays at zero and "Duplicates suppressed" counts the saves.

## Why this fits a senior cloud platform role for connected health devices

- **Devices that drop offline on networks you do not control** are the normal case here, not an error path: the cloud holds the command, the sensor pulls it when it reconnects.
- **Retries and idempotency** are the core of every integration on the path from device to cloud to downstream systems; this shows the difference between at-least-once delivery and exactly-once effect, with a switch to turn dedupe off and see the damage.
- **Readings reach the cloud even after an outage**, so ML datasets and care-staff alerts are built on complete data, and the lag is measured.
- **Failures are grouped by root cause with community and sensor counts**, which is what an on-call engineer needs at 3 a.m. instead of 120 separate alerts.
- **Credential expiry and firmware gates** stand in for the access-control and release discipline a fleet handling health data needs.

## Why it is built this way

- **Cloud accepts, device pulls.** A command is durable the moment it is queued. Delivery happens when the device connects, batched to what the link can carry (20, 3 or 2 commands per session).
- **At-least-once delivery, exactly-once effect.** A flaky link can drop after the device ran a command and before the ack. The cloud redelivers; the device recognises the command id and acknowledges without running it again.
- **Commands expire.** A command that outlives its validity window is dead-lettered with a cause, never run late.
- **Metadata sync is cursor based.** A device uploads only what it recorded since its last confirmed sync, so a reconnect after hours costs one catch-up, not a full copy.
- **Failures are grouped, not listed.** Operators read four root causes with sensor and community counts.

## Run it

```
docker build -t care-device-fleet-sync-lab .
docker run -p 8080:8080 -e PORT=8080 care-device-fleet-sync-lab
```

Without Docker: `pip install -e ".[dev]"`, then `uvicorn devsync.api:app` and `pytest -q`.

## Technical details

- Python 3.11, FastAPI, one static page, no database; state is in memory and resets on restart. Non-root container on `$PORT`, health at `GET /health`.
- `sim.py` holds the whole model: a seeded `random.Random` drives link availability, drops and credential state, so the same seed gives the same run.
- API: `GET /api/state`, `GET /api/options`, `POST /api/reset`, `/api/command`, `/api/tick`, `/api/partition`.
- Tests in `tests/test_core.py` cover determinism, backlog then drain after a partition, dedupe on and off, grouped failures and metadata replay.
