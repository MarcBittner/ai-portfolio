# eld-feed-delivery-console

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://eld-feed-delivery-console-demo.tanglement.dev

![ELD feed delivery console](docs/screenshot.png)

Trucks report position, speed and driver hours through an electronic logging device (ELD). Every ELD provider sends that data in its own shape, and insurers and factoring companies want one clean feed of it that does not lose anything. This demo takes pings from three providers, turns them into one format, sends them on only for carriers that opted in, and shows where every ping ended up. All data is invented.

## Try it

1. Press **Reset demo**, then **Send ping burst**. About 600 new events are stored and redeliveries are ignored. **Why events are held** lists NorthAxle, which has no published adapter, and a few RoadLog pings with an impossible latitude.
2. In **NorthAxle adapter**, press **Test adapter**: 0 of 4 sample payloads pass, because speeds come out wrong and one duty status is unknown. In the spec, change `"speed_unit": "mph"` to `"mps"` and add `"SLEEPER": "sleeper"` inside `duty_codes`. Press **Test adapter** (4 of 4), then **Publish and replay**. The held NorthAxle pings are processed and delivered.
3. Under **Quickpay Factoring**, press **Break endpoint**, then **Send ping burst**. Deliveries retry, become dead letters after about ten seconds, the error budget burns and a page appears.
4. Press **Fix endpoint**, then **Replay dead letters**. The dead letter count returns to 0. A latency ticket remains, because those pings did arrive late.
5. Press **Crash a worker mid-batch**. The message shows the same number queued before and after the crash, and **Unaccounted** stays 0.

## Why it is built this way

- The raw payload is stored before anything reads it. A bad mapping or a new provider holds events instead of dropping them, and a fixed adapter replays them.
- A provider integration is a small spec, not new code. It publishes only when its recorded payloads produce the values the truck reported, which catches a wrong unit that looks plausible.
- PostgreSQL is the queue. A worker claims a batch with `FOR UPDATE SKIP LOCKED` and finishes it in one transaction, so a crash puts the batch back and a unique key stops redeliveries.
- Consent is applied when a delivery is created, so a customer's queue never holds a carrier that did not opt in.

## Technical details

- Python 3.11, FastAPI (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL, one static page.
- Providers post to `POST /api/webhooks/{provider}`, which answers 202 once the payload is stored. A background worker normalizes and delivers.
- Deliveries are signed with HMAC SHA-256, retried after 1, 2 and 4 seconds, then kept as dead letters. Targets: 99.9% success and p95 under 5 seconds.
- Tests: pytest against a real PostgreSQL covering unit conversion, duplicates, consent, the worker crash, adapter publish and replay, dead letters and signatures.
- Not included: sign-in, outbound HTTP (customer endpoints are simulated inside the app), a streaming service such as Kafka or Kinesis, cloud infrastructure code.
- One Docker image with its own PostgreSQL, or set `DATABASE_URL`. Data resets on restart and visitors share it.

```sh
docker build -t eld-feed-delivery-console . && docker run -p 8080:8080 eld-feed-delivery-console
```
