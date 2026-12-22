# bathroom-sensor-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bathroom-sensor-pipeline-demo.tanglement.dev

![care alerts and the pipeline counts after one simulated hour](docs/screenshot.png)

Smart toilet seats in senior living communities scan what residents leave behind, so care staff can catch bleeding, dehydration or infection early. That only works if every scan gets to the cloud once, over Wi-Fi nobody on the team controls. This demo runs that chain and lets you break it: cut a building's Wi-Fi, break the customer's care-record system, or ship bad seat firmware. All residents, seats and readings are invented.

## Try it

1. Press **Reset**, then **Run 1 hour**. **Care alerts** lists a possible GI bleed, dehydration, UTI risk and constipation. Press **Trace** on the GI bleeding row to see the scan image, each step it took and the message sent to the care record.
2. Press **Cut Wi-Fi at Harbor House**, then **Run 1 hour**. **Held on seats** rises and **On-call** opens one incident for the whole building, not one per seat.
3. Press **Restore Wi-Fi at Harbor House**, then **Run 15 minutes**. **Held on seats** returns to 0. The flaky link sends uploads twice, and **Duplicates ignored** counts them.
4. Press **Break the care-record API**, then **Run 1 hour**. Deliveries retry, then show **dead letter**. Press **Fix the care-record API**, then **Replay dead letters**. **In care record** matches **Care alerts**, with no doubles.
5. Press **Release firmware 2.5.0**, then **Run 15 minutes**. The new firmware corrupts images on one test building, is rolled back, and a SEV1 incident records it. Press **Run 15 minutes** again: the seats resend and **Held on seats** is 0.

## Why it is built this way

- A seat keeps each scan until the cloud acknowledges it, so an outage or a bad release delays data but does not lose it.
- Device and sequence number identify an upload, so sending it again is always safe.
- Some failed calls to the care record did save the record. Each delivery carries a fixed key, so a retry or replay cannot create a second one.
- A release goes to one building first and rolls back on rejected uploads, without waiting for a person.

## Technical details

- Python 3.11, FastAPI, PostgreSQL 15 through psycopg with parameterised SQL.
- `POST /api/intake` is the seat-facing endpoint: per-device HMAC signature, image checksum, cleanup of messy numbers. API docs at `/docs`, counters at `/metrics`, one JSON log line per action.
- In the live demo PostgreSQL holds the image store, queue, warehouse table and care-record system, and time is simulated.
- `infra/main.tf` is the AWS setup (encrypted S3, SQS with dead-letter queue, least-privilege worker policy, CloudWatch alarms to SNS). It passes `terraform validate` and has not been applied. `src/scanpipe/aws.py` holds the S3 and SQS adapters, tested against stubbed AWS clients and not wired into the live demo.
- `snowflake/load.sql` is the warehouse load, safe to run twice. It has not been run against Snowflake.
- Tests: pytest for the rules, the adapters and the whole chain against a real PostgreSQL, run in CI.
- Screening thresholds are invented and are not clinical guidance. Not included: user sign-in, HIPAA controls, real seats.

```sh
docker build -t bathroom-sensor-pipeline . && docker run -p 8080:8080 bathroom-sensor-pipeline
```
