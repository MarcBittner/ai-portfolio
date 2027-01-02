# Did the new AI model make our support answers worse?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://model-swap-answer-alarm.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-SDK-425CC7?logo=opentelemetry&logoColor=white)](https://opentelemetry.io/)

A store's AI assistant gets a new model. It stays up, answers faster and costs less, but one kind of
question now gets worse answers. Only some answers are ever checked. This replays the day to see
whether an alarm catches that kind, and what changing it back saves.

**Live demo: [model-swap-answer-alarm.demo.tanglement.ai](https://model-swap-answer-alarm.demo.tanglement.ai)**

The store, customers, answers, prices and figures are all made up.

![The result of a replay with 1 in 4 answers scored](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-swap-answer-alarm/docs/screenshot.png)

## Try it

1. Press **Replay the day**, with **1 in 10** answers scored. The alarm misses the drop: 106 customers got a wrong answer, and Warranty reads "Too few scores to tell".
2. Set **How many answers get scored** to **1 in 4**.
3. Press **Replay the day**. The alarm goes off at 5:09 PM, 23 customers are affected, and scoring costs $14.78 a day instead of $9.10.
4. Press **▲ Worse** in the Warranty row. You see one wrong answer, the old model's answer to the same question, and the settings change.

## What it does

| Part | What it does |
|---|---|
| Result line | Says which kind got worse, when it was noticed and how many customers it hit |
| Monitor line | Uptime, response time, errors, cost and cut-off answers. All look good or better |
| Table | Right answers before and after, per kind: **Worse**, **No drop seen** or **Too few scores to tell** |
| One wrong answer | Question, store paper, model step, answer, scorer's verdict and the old model's answer |
| **Download this trace (OTLP/JSON)** | The saved record of that request |
| Count | How the alarm and a common alert did on 100 made days |
| Chart | A running score for each kind, with the alarm line |
| **Reset sample data** | Back to the first visit |

## Why it is built this way

- **Each kind is watched alone.** Warranty is about 9 in 100 questions, so the overall average hardly moves. A running sum per kind (a Bernoulli CUSUM) rises on wrong answers and falls on right ones.
- **The false alarm promise is tested.** The alarm line was set on 50 good days to raise alarms on at most 1 in 30. On 50 unseen good days it broke that at 1 in 4 scored, with 5 alarm days. Fifty days are too few to hold it tightly.
- **Quiet is not the same as fine.** A kind with too few scores says so, and states how large a drop could still hide.
- **Look-alikes are kept apart.** More warranty questions or a changed scorer raise no alarm, and missing scores are left out and counted. Each has a made day and a test. The scorer marks 40 stored answers again every hour.
- **The alarm cannot peek.** It gets time, kind, verdict and the scorer check. A test breaks the access to the old model's answers and the true verdicts, and the alarm still goes off.

![One wrong warranty answer beside the old model's answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-swap-answer-alarm/docs/detail.png)

### The count

Run once on 100 put-away days, 50 with a drop and 50 good. The common alert watches each kind's average score over the last 60 minutes, tuned on the same days.

| Scored | This alarm noticed | Median hours | False alarm days | Common alert noticed | Median hours | False alarm days |
|---|---|---|---|---|---|---|
| 1 in 20 | 29 | 7.4 | 0 | 7 | 11.3 | 0 |
| 1 in 10 | 43 | 6.9 | 0 | 23 | 4.6 | 5 |
| 1 in 4 | 48 | 2.2 | 5 | 41 | 3.8 | 2 |
| every one | 49 | 0.8 | 1 | 48 | 0.9 | 4 |

With every answer scored the two are close. At 1 in 10 the common alert was sooner on the days it noticed, but it noticed far fewer.

## Who runs it this way

The request records use names from OpenTelemetry's conventions for generative AI, release v0.1.0, marked "Development": https://github.com/open-telemetry/semantic-conventions-genai. The script in `scripts/make_traces.py` records each made request with the OpenTelemetry Python SDK and writes OTLP/JSON. A test checks every standard name against a saved list. Our own fields start with `support.`.

- LangSmith scores live traffic at a chosen sampling rate (its example: 10 percent, to control cost): https://docs.langchain.com/langsmith/online-evaluations-llm-as-judge. It alerts on errors, cost, latency and feedback scores over a time window, which is the common alert compared here: https://docs.langchain.com/langsmith/alerts
- LangSmith and Amazon CloudWatch each document an address that takes OpenTelemetry traces: https://docs.langchain.com/langsmith/trace-with-opentelemetry and https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-OTLPEndpoint.html
- Prompt flow's tracing follows the OpenTelemetry specification: https://microsoft.github.io/promptflow/how-to-guides/tracing/index.html
- None of the three runs here, and no screen of theirs is copied.
- A paper on watching yes or no results for a change takes the Bernoulli CUSUM (Reynolds and Stoumbos, 1999) as the best case when both shares are known: https://arxiv.org/abs/1212.6020

## Architecture

```mermaid
flowchart LR
  S[make_traces.py with OpenTelemetry] --> F[Saved OTLP/JSON]
  F --> Q[(SQLite in memory)]
  Q --> D[detector.py: alarm]
  D --> R[replay.py: change back and count]
  T[Old model and true verdicts] --> R
  R --> P[Web page]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 standard library |
| Data | SQLite in memory, loaded from OTLP/JSON |
| Page | Plain JavaScript and SVG |
| Records | OpenTelemetry Python SDK, only to make the files |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/model-swap-answer-alarm
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m swapalarm
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no cookies, nothing a visitor does is stored.
- **Data:** one saved day with full records (seed 1, the first, not picked for its result) and 200 days of kind and verdict. A key file fixed the drops before the alarm was written. No AI model runs.
- **Tests:** the hard rule, the look-alikes, the limits, cut-off answers, cost and page figures.
- **Assumptions:** warranty goes from 6 to 30 wrong in 100 on the shown day. A person changes it back ten minutes after the alarm. The saved day holds a verdict for every answer, and the replay reads only your share.
- **Limits:** a scorer that changes between two hourly checks could raise an alarm for up to an hour.
- **Left out:** automatic change back, messages, live model calls and a second day.
- **Main choice:** a running sum per kind, not a windowed average, because scores are few.
- **At ten times the size:** keep the running sums in a store that survives restarts, and load records as they arrive.
- **People's data:** none here. Real traces would hold customers' words, so the privacy law that applies would need reading first.
