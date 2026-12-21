# llm-task-queue-aws

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![Job API, queue simulation and AWS plan with lint](docs/screenshot.png)

A Python / FastAPI backend for an AI product whose traffic is bursty and whose jobs call a slow, sometimes failing LLM: a REST API that accepts jobs safely, an SQS-style queue that keeps throughput up without double-applying work, and the AWS infrastructure (ECS, SQS, RDS, S3, CloudFront, VPC) written as Terraform and checked for least privilege and cost.

**Live demo:** https://llm-task-queue-aws-demo.tanglement.ai · simulated model, synthetic jobs.

## Try it in three minutes

1. **Submit jobs.** Press *Submit job*. The API answers `202` with a job id, the worker finishes it and the page shows the result, labelled as coming from a simulated model. Press *Submit the same request again*: the same `Idempotency-Key` returns the same job with `replayed: true` and no second job. Press *Send 8 rapid requests*: after the burst allowance the API answers `429` with `Retry-After`.
2. **Simulate load and tune it.** Press *Run simulation* with the defaults: the visibility timeout (2 s) is shorter than the mean job (3 s), so the queue hands running jobs to a second worker. The result shows the duplicate executions, and that effects applied still equal completed jobs, because the worker records each job id once. Failed jobs retry; poison jobs end in the dead-letter queue; `lost` stays 0. Press *Sweep visibility timeout* to see redeliveries and duplicates fall as the timeout grows past the job time, and p95 and total time change.
3. **Plan the AWS side.** Press *Generate and lint plan*: Terraform for the VPC, queue and dead-letter queue, database, S3 and CloudFront, and the ECS services, with seven checks all passing and a monthly cost estimate. Press *Generate a sloppy plan*: wildcard IAM, no dead-letter queue, unencrypted public database, public bucket and public tasks fail the same checks.

## Why it is built this way

- **At-least-once delivery, exactly-once effect.** The queue redelivers any job not deleted before its visibility timeout, as SQS does. Safety comes from an idempotent effect keyed on the job id, not from hoping the timeout is long enough.
- **Retries are bounded.** After `max_receives` a job moves to the dead-letter queue instead of looping; the simulation counts every job as completed or dead-lettered and fails the test if any is lost.
- **Idempotent submit.** `Idempotency-Key` is scoped per tenant, so a client retry after a timeout cannot create a second LLM call.
- **Backpressure at the edge.** A per-tenant token bucket returns `429` with `Retry-After`.
- **Tuning with numbers.** The simulation uses the same queue class as the live API, in virtual time with a seed, so a change of worker count or timeout is a reproducible experiment.

## Technical details

- Python 3.11, FastAPI, Pydantic; no database, broker or LLM at runtime. State is in memory and resets on restart.
- `queue.py`: visibility timeout, receive counting, dead-letter move, deduplicated send, injected clock. `sim.py`: discrete-event simulation with log-normal job times, transient and poison failures, deferred deletes, percentiles and a list-price cost estimate. `infra.py`: renders five Terraform files and runs seven text checks; it does not run Terraform, and the checks are string rules, not a substitute for a real policy engine.
- Cost figures are approximate us-east-1 list prices for Fargate, RDS and NAT only; they are an estimate, not a quote.
- The REST contract is the three `/v1` endpoints above; gRPC is not implemented.
- Run locally: `pip install -e ".[dev]" && pytest -q && uvicorn llmqueue.api:app --port 8080`.
