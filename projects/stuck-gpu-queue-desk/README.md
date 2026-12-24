# Stuck GPU Queue Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stuck-gpu-queue-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A GPU host fails and comes back, but the job queue stays full. The GPUs are busy with
requests whose callers gave up long ago. This desk tells the engineer on call whether waiting will
help, tries the ways out on that queue, and provides the script that removes the dead jobs without
losing paid ones.

**Live demo: [stuck-gpu-queue-desk-demo.tanglement.dev](https://stuck-gpu-queue-desk-demo.tanglement.dev)**

All incidents, jobs and traffic are invented.

![Busy GPUs whose work reaches nobody, and who the queued jobs are for](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-gpu-queue-desk/docs/screenshot.png)

## Try it

1. Open the page. **Lost host is back, queue is not** is loaded: 24 GPUs are busy, almost all for callers who have left, and 9,425 jobs wait.
2. Press **Compare the ways out**. Waiting, adding 8 GPUs and purging do not bring the service back in 30 minutes. **Park dead jobs every 10 s** does, in about 2 minutes, and loses no webhook job.
3. Press **Rehearse the drain**, then **Kill it half way**, then **Run the drain**. 344 live jobs remain, none lost and none doubled.
4. Press **Traffic jumped, all hosts healthy** and open **2 Ways out**. Now some callers must be refused. Type `8` in **Spare GPUs**, press **Work it out again**, and the advice changes to adding them.
5. Press **Someone sent a big video batch**. The advice is to wait. Under **4 Next time**, the queue-depth alert would have woken somebody for nothing.

## Screens

| Screen | What it does |
|---|---|
| 1 The queue now | GPU time per minute, in time or too late, and who each queued job is for |
| 2 Ways out | Six to nine ways out tried on this queue, one advised, and a form for your own mix |
| 3 Rehearse the drain | Runs, kills and undoes the drain on a copy, and gives the script and its command |
| 4 Next time | Replays two alerts on the incident, with Prometheus rules and an incident note |
| Use your own queue | Reads a RabbitMQ queue dump and a job log |

## Why it is built this way

- **It says why a queue does not clear.** It compares the GPUs needed for first attempts with the GPUs needed once every caller times out and retries. Room for only the first means the queue feeds itself.
- **Paid work comes first.** A caller on the line retries. A webhook job is sent once. Among the ways out that recover, the desk picks from those that lose the fewest webhook jobs, even when another one fails fewer callers.
- **A kill cannot lose a job.** The drain copies a dead job to a parking queue, waits for the broker's confirmation, and only then acknowledges the original. Live jobs are given back, not sent again.
- **The rehearsal is the script.** The page and the download use the same file, `drain.py`.
- **It is checked against a real RabbitMQ.** The tests kill and rerun the drain on classic and quorum queues. They also run real workers and retrying callers: under 10% are served without the drain, over 90% with it.

![A drain killed half way, then finished with nothing lost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-gpu-queue-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Queue dump and job log] --> I[intake.py: rates, GPU time, history] --> A
  A --> V[advise.py: verdict and ways out] --> S[sim.py: pool, queue, retries]
  A --> R[drain.py on an in-memory copy]
  A --> N[after.py: alerts and note]
  D[drain.py on the command line] --> Q[(RabbitMQ)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | HTML, CSS and JavaScript, no build step |
| Drain script | Python standard library, and pika for the broker |
| Tests | pytest, with RabbitMQ 4 in CI |

## Run it

Needs Python 3.11, and Docker for the broker tests.

```bash
pip install -e ".[dev]"
python -m uvicorn stuckqueue.main:app --app-dir src --port 8080 &
pytest -q
docker run -d -p 5672:5672 rabbitmq:4 && sleep 20
TEST_AMQP_URL="amqp://guest:guest@127.0.0.1:5672/%2F" pytest -q
```

## Technical details

- **Privacy:** the server keeps no visitor data.. **Reset sample data** returns to the first incident.
- **Your files:** the dump is what the RabbitMQ management API returns. Jobs carry `x-job-key`, `x-attempt`, `x-deadline`, `x-model` and `x-reply` headers. Without a deadline, the publish time and the caller's timeout are used. A job with neither is kept.
- **Limits:** 20,000 messages, 60,000 log lines, 14 MB together, 60 new jobs a second.
- **The model:** one first-in-first-out queue, any GPU can run any model, and GPU time varies by 15% around the log's average. Model switches and the drain's own seconds are left out. Outcomes are estimates.
- **The drain on a live queue:** it holds the whole queue while it decides, so workers wait for a moment. Quorum queues return jobs in a scrambled order after a dropped connection, so it sorts by publish time and gives live jobs back one at a time.
- **Alerts:** `gpu_job_seconds_total` is a counter your workers would have to export.
- **Sample data:** the same simulator plays the three incidents from a fixed seed.
- **Not included:** a broker connection from the page, sign-in, and gateway or cluster changes.
