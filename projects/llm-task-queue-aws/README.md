# llm-task-queue-aws

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://llm-task-queue-aws-demo.tanglement.dev

![a load simulation of the job queue and the checks on the cloud plan](docs/screenshot.png)

An app that sends work to a language model gets bursts of requests, and each job is slow and sometimes fails. This backend accepts jobs without doing any of them twice by mistake, limits floods, and shows what running it in the cloud would look like and roughly cost. Jobs and model answers are simulated.

## Try it
1. Press **Submit job (Idempotency-Key: demo-1)**, then **Submit the same request again**. The second reply returns the same job, marked `replayed`.
2. Press **Send 8 rapid requests**. Some are accepted and the rest get `429` with a time to wait.
3. Press **Run simulation**, then **Sweep visibility timeout**. You see redelivered and dead-lettered jobs, none lost, and how a longer timeout removes duplicate runs.
4. Press **Generate and lint plan**: seven checks pass and a monthly cost estimate appears. Press **Generate a sloppy plan**: the same checks fail.

## Why it is built this way
- **A job may be delivered twice but takes effect once.** The effect is keyed on the job id, so safety does not depend on the timeout being long enough.
- **Retries are bounded.** After a set number of attempts a job moves to a dead-letter queue instead of looping.
- **The simulation runs the same queue code as the live API,** in virtual time with a fixed seed, so a tuning change can be repeated exactly.

## Technical details
- Python 3.11, FastAPI, Pydantic. No database or message broker at run time; state is in memory and resets on restart.
- `queue.py` is an SQS-style queue with visibility timeout and dead-letter move. `sim.py` is the load simulation. `infra.py` writes Terraform for ECS, SQS, RDS, S3, CloudFront and a VPC, and runs seven text checks on it.
- Tests cover the queue, the API, the simulation's job accounting and the plan checks.
- Not included: the Terraform is never applied, and the checks are string rules, not a policy engine. Costs are approximate list prices, not a quote. No gRPC, no real model.

```sh
docker build -t llm-task-queue-aws . && docker run -p 8080:8080 llm-task-queue-aws
```
