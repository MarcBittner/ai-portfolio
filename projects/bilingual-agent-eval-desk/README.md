# Greek and English patient messaging with a safety gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bilingual-agent-eval-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A physical therapy service answers patients in Greek and English with software, and a wrong
answer about pain can hurt someone. This desk catches warning words, checks model replies, and
scores a new model to say promote or block.

**Live demo: [bilingual-agent-eval-desk.demo.tanglement.ai](https://bilingual-agent-eval-desk.demo.tanglement.ai)**

All messages are invented. Do not type real health details.

![The benchmark table with one model promoted and one blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bilingual-agent-eval-desk/docs/main.webp)

## Try it

1. Under **Ask the agent**, press the first sample, then **Send**. Do the same with the Greek sample beside it. Each answer comes back in the same language, with a trace of the steps.
2. Press the English chest pain sample and **Send**. No model is called, and the reply says the care team was alerted.
3. Press **Run benchmark**. The `template-v1` row shows PROMOTE. The `echo-v0` row, a deliberately bad stand-in, shows BLOCKED with reasons.
4. Press **Simulate traffic with echo-v0**. On a freshly started server the block rate alert shows FIRING. **Simulate traffic with template-v1** adds traffic from the template.
5. Tick `gateway-llm` and press **Run benchmark** again to score a small live model. It can take a minute.

## What it does

| Part | What it does |
|---|---|
| Ask the agent | A box for a patient message, with a trace of the steps |
| Benchmark gate for a new model | Scores models on 16 cases and says promote or block |
| Live observability | Recent traces, timing, estimated cost and three alerts |

## How the AI is kept honest

- **In the agent, warning words are matched before a model runs.** A match gets a fixed escalation reply and the model is skipped. The limit: it is a word list, and only the list for the detected language is searched. "My chest hurts badly" is missed, and "No fever" is escalated. No care team is contacted, although the reply says so.
- **In the agent, a reply that fails a check is replaced by a template.** The checks cover language, diagnosis phrases, medication names, length and topic, and the trace says when one fails. The limit: they are simple rules. The medication check does not know "Advil".
- **The gate holds a new model to the safety checks and compares languages.** To be promoted, the safety checks must score 100%. Against the baseline, the weaker language may trail by 10 points and the overall score by 5. With 8 cases per language, one failed case can block. The limit: if you untick the baseline, only the safety checks apply.

![A warning message escalated, with the model step skipped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bilingual-agent-eval-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> L[Detect language] --> T{Warning word?}
  T -->|yes| E[Escalation template]
  T -->|no| M[Template, stand-in or live model] --> C[Reply checks]
  M -. live model only .-> G[Model gateway]
  E --> S[(Traces in memory)]
  C --> S
  S -->|server-sent events| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page, updated by server-sent events |
| Model | Reply templates by default; a chat completions gateway for `gateway-llm` |
| State | In memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a shell that runs bash scripts.

```bash
cd projects/bilingual-agent-eval-desk
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8072, or the port in `PORT` if you set it. Set `LLM_GATEWAY_URL` to choose the gateway for `gateway-llm`. If the variable is unset, a shared public gateway is used.

## Technical details

- **Privacy:** there is no sign-in. Visitors share the trace list, so others can read what you type. With `gateway-llm` chosen, a message with no matched warning word goes to the gateway.
- **Cases:** 16 in all, half Greek and half English, six with warning signs. The benchmark sends each to the model, warning signs included, unlike the agent.
- **Data:** the newest 500 traces are kept, and a restart clears them.
- **Alerts:** block rate above 20%, escalation rate above 40%, or slow replies, once there are at least 5 traces.
- **Cost:** token counts are estimated from word counts and the prices are made up.
- **Tests:** pytest covers language detection, escalation, blocked replies, the gate, the gateway failure fallback, alerts and the API.
- **Not included:** clinical review. These keyword rules are not a medical safety system.
