# Irrigation IoT backend lab

Live demo: https://irrigation-iot-backend-lab.demo.tanglement.ai

A sprinkler controller in a yard and a phone app in someone's hand both depend on one backend. This lab is a small, working slice of that backend: the REST API the app calls, the MQTT side the device talks to, the alarms that tell you when a device has gone quiet, and the Terraform that builds it all.

## Try it (about 3 minutes)

1. Open the live demo and press **Run the 3-minute walk**.
2. Read the steps in order. A controller is registered through the API, a watering run is queued, the device reports back and the pending change clears.
3. Look at the bad cases: a duplicate registration (409), a zone that does not exist (422), a malformed sensor reading and a message from an unknown device, both of which end up in the dead-letter list.
4. Read the alarms step (low battery, valve open with the valve commanded closed, dry soil, dead letters) and the final Terraform review.

Endpoints you can call yourself: `/api/devices`, `/iot/shadow/{thing}`, `/iot/publish`, `/iot/log`, `/monitoring/alarms`, `/infra/review`.

## Why it is built this way

- **Lambda handlers are plain functions** with the AWS signature `handler(event, context)`, so the same code runs in a real Lambda. The route table mimics an API Gateway proxy integration, including 404, 405 and a 500 when a handler raises.
- **Device state goes through the Device Shadow.** The app never talks to the device; it writes desired state, the device reports, and the difference (the delta) is what is left to do. Redelivered messages must not double-count, so telemetry is keyed on device and timestamp.
- **Bad data is visible, not silent.** A rule that fails sends the message to a dead-letter list, and a non-empty list raises an alarm.
- **The Terraform is checked against the app.** `/infra/review` fails if a route has no Lambda or log group, an IoT rule has no target, or an alarm threshold in Terraform differs from the one the app evaluates.

## Technical details

- Python 3.11, FastAPI, no database: DynamoDB-shaped tables are in memory and reset on each walk.
- `src/iotlab/`: `lambdas.py` (handlers), `apigw.py` (routing), `iot.py` (topic filters, shadows, rules), `monitoring.py` (alarms), `infra.py` (Terraform review), `scenario.py` (the guided walk).
- `terraform/`: Lambda functions, log groups, IoT topic rule with SQS error action, DynamoDB table, SNS topic and CloudWatch alarms. It is reviewed by `infra.py`, not applied, in this demo.
- Tests: `pytest -q` (topic matching, shadow delta, validation, idempotent ingest, dead letters, alarms, Terraform drift, HTTP walk). CI is the repo's `projects-ci` job for this project.
- Scope: this simulates the AWS services in process. It does not call AWS.
