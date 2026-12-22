# fleet-tracker-ingest-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://fleet-tracker-ingest-gate-demo.tanglement.dev

![design review verdict and live ingest screen](docs/screenshot.png)

A company that tracks construction equipment has trackers on machines in the field, and many of them run old firmware that cannot be updated quickly. A change to the message they send can silently stop their readings. This demo replays recorded messages against a proposed change and blocks it if any machine would drop off, then shows what the live pipeline does when data is bad, repeated or late, or the database fails. The fleet and all data are invented.

## Try it

1. Under **Proposal** choose **Make battery_pct required** and press **Run review**. It reads **Blocked: 4 of 10 trackers in the field would be rejected** and names firmware 3.8. Choose **Add fuel_pct as an optional field** and run again: **Approved**.
2. Press **Reset demo**, then **Send field traffic**. The tiles show 10 readings stored, 2 resends ignored, 1 late reading kept in history only, and the dead-letter queue lists one bad message from GR-055.
3. Press **Cut database writes for 6 seconds**. Retries climb, then 13 events move to the dead-letter queue marked **Can replay** and the error budget is spent.
4. Wait for **Database healthy.** and press **Replay dead letters**. All 13 are processed and only the bad messages stay behind.

## Why it is built this way

- The design review replays real message shapes instead of comparing two schemas on paper, so it can say which firmware and how many machines would break.
- Every consumer goes through one small library (`src/lib/consumer.ts`): acknowledge only after the work is saved, retry a fixed number of times, then dead-letter. Teams get the failure handling without writing it again.
- The event id is the database key and the last-position table only moves forward in time, so resends and late arrivals are harmless by construction.
- Bad data is not counted against the reliability target, because retrying cannot fix it. Events lost to an outage are counted until they are replayed.

## Technical details

- Node.js and TypeScript, RabbitMQ through amqplib with publisher confirms, PostgreSQL through pg with parameterised SQL. A plain HTML page calls a JSON API.
- `GET /health` checks the database and the broker. `GET /metrics` gives Prometheus text: events by outcome, queue depth, ingest lag, error budget.
- Retries wait in a queue with a message expiry that routes back to the main queue, so no consumer sleeps or spins.
- One Docker image starts its own RabbitMQ and PostgreSQL, or uses `AMQP_URL` and `DATABASE_URL`. Data resets on restart, and visitors share it.
- Tests: contract and review rules, plus the pipeline against a real RabbitMQ and PostgreSQL (duplicates, late readings, bad data, outage and replay). Both run in CI.
- Not included: sign-in, a schema registry, real devices, multiple consumer instances, cloud deployment files.

```sh
docker build -t fleet-tracker-ingest-gate . && docker run -p 8080:8080 fleet-tracker-ingest-gate
```
