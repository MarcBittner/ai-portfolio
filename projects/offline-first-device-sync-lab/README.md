# offline-first-device-sync-lab

A control plane for thousands of devices that are often offline. This lab simulates 120 of them in five regions on good, thin and flaky links. You queue commands in the cloud, cut a region off, bring it back, and watch what the platform does: queued commands drain in order when each link returns, device metadata recorded while offline is replayed, a command is never applied twice, and every failure is grouped by its root cause instead of listed one device at a time.

The fleet, links and failures are synthetic and seeded, so a run is repeatable.

## What to try (about three minutes)

1. Choose **set_capture_profile**, target **all**, and press **Queue command**. Press **Tick +5**: online devices acknowledge, the rest keep the command waiting.
2. Press **Cut link** on `apac`, queue **rotate_access_policy** to `all` with **valid for 60 ticks**, and press **Tick +20**. The `apac` backlog grows and nothing is lost. (Leave the default 12 and the cut-off devices dead-letter it as `ttl_expired` instead.)
3. Press **Restore link** on `apac`, then **Tick +20**. The backlog drains and "Metadata events replayed" rises as devices upload what they recorded while offline.
4. Read **Failures grouped by root cause**: link drops after the device ran the command but before the ack arrived, expired credentials, firmware too old for the command, and commands that outlived their validity window.
5. Untick **idempotent delivery**, repeat steps 1 and 4, and watch "Applied twice" go above zero on flaky links. With the box ticked it stays at zero and "Duplicates suppressed" counts the saves.

## Why it is built this way

- **Cloud accepts, device pulls.** A command is durable the moment it is queued. Delivery happens when the device connects, batched to what the link can carry (20, 3 or 2 commands per session).
- **At-least-once delivery, exactly-once effect.** A flaky link can drop after the device ran a command and before the ack. The cloud redelivers; the device recognises the command id and acknowledges without running it again.
- **Commands expire.** A command that outlives its validity window is dead-lettered with a cause, never run late.
- **Metadata sync is cursor based.** A device uploads only what it recorded since its last confirmed sync, so a reconnect after hours costs one catch-up, not a full copy.
- **Failures are grouped, not listed.** Operators read four root causes with device and region counts.

## Run it

```
docker build -t offline-first-device-sync-lab .
docker run -p 8080:8080 -e PORT=8080 offline-first-device-sync-lab
```

Without Docker: `pip install -e ".[dev]"`, then `uvicorn devsync.api:app` and `pytest -q`.

## Technical details

- Python 3.11, FastAPI, one static page, no database; state is in memory and resets on restart. Non-root container on `$PORT`, health at `GET /health`.
- `sim.py` holds the whole model: a seeded `random.Random` drives link availability, drops and credential state, so the same seed gives the same run.
- API: `GET /api/state`, `GET /api/options`, `POST /api/reset`, `/api/command`, `/api/tick`, `/api/partition`.
- Tests in `tests/test_core.py` cover determinism, backlog then drain after a partition, dedupe on and off, grouped failures and metadata replay.
