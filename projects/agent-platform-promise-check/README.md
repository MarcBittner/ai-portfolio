# What does this change break on an AI agent platform?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-platform-promise-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![MCP Python SDK](https://img.shields.io/badge/MCP-Python_SDK-555)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

For the architect who answers for a platform of AI agents. A team asks for a change that sounds
harmless. This page builds the platform with it, sends real requests and shows which design promise
stops being true, with the requests that prove it.

**Live demo: [agent-platform-promise-check.demo.tanglement.ai](https://agent-platform-promise-check.demo.tanglement.ai)**

Made-up company, people and records. Nothing is connected to a real system.

![The decision, the proof and the six promises](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-promise-check/docs/screenshot.png)

## Try it

1. Leave **A. Keep answers and share them** chosen and press **Check this change**. Promise 1 breaks: Raj gets the pay band that Ines was allowed to see.
2. Press **With the architect's condition**. All six hold. The cost box shows how much reuse is left and what the model then costs.
3. Choose **B. Let one agent hand to another** and press **Check this change**. Tom ends up in Admins after approving their own request through the service desk.
4. Open **The test behind it** under any promise, or press **Download the page “Architecture” as Markdown**.

## What it does

| Part | What it does |
|---|---|
| Decision and switch | As asked, or with the condition |
| Proof | The requests in order, on a fresh platform |
| Six promises | Holds or broken, requests tried, the test as text |
| Pair check | 900 pairs: the second answer must match the one given alone |
| Hand-over check | Handed requests against asking directly |

## Figures

| | Result |
|---|---|
| Usual tests under the three changes | all 24 green, every time |
| Damaged gateways the usual tests noticed | 2 of 20 |
| Damaged gateways this check noticed, first run | 13 of 20 |
| After tests were added for the misses | 20 of 20, not a blind test |

An AI helper saw the promises and the gateway, never the tests, and wrote 20 small faults
(`tools/faults.json`; one was later pointed at a changed line). The first run missed: scope joined instead of cut, run limit too wide, rights
key without the team, the affected person may approve, a removal applied at once, article text
starting an approval, a lost actor chain. The added tests also found a real fault in the condition for
change A: an answer kept for one person outlived that person's move to another team.

## How the AI is kept honest

- **Answers typed first.** 40 requests, ten awkward, got their correct agent and call before any model saw them.
- **Limit fixed first.** Today's model scored 120 of 120 on both steps. That went into `limits.yaml` before the small model was asked.
- **Told as it came out.** The small model filled in 119 of 120: asked to approve a change, it asked back instead.
- **The gateway decides, not the model.** Rights are checked in code on every call.
- **Recorded.** Claude Haiku 5.5 and Sonnet 5.6, 2027-01-01. No model is called when the page runs.

![The hand-over proof and the broken promises](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-promise-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> C[Check: 24 usual tests, six promise tests]
  C --> G[Gateway: passes, rights, stored answers, trace]
  G -->|in memory| T[MCP server: nine tools]
  C --> R[Recorded model answers]
```

A run gets a signed pass for ten minutes. On a hand-over the person stays, the new agent is added and
the scope is the intersection. Trace records use OpenTelemetry names; `enduser.id` for the person is
our addition.

## Who runs it this way

- Putting small faults into changed code to see whether tests notice: Google does it in code review
  ([testing blog](https://testing.googleblog.com/2021/04/mutation-testing.html), [paper](https://research.google/pubs/state-of-mutation-testing-at-google/)).
- Tests that hold a system to its architecture goals in the delivery pipeline:
  [fitness functions](https://www.thoughtworks.com/insights/articles/fitness-function-driven-development).
- Least privilege and permission boundaries for agents:
  [AWS Generative AI Lens](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gensec05-bp01.html).
- Testing access rules like code: [Open Policy Agent policy testing](https://raw.githubusercontent.com/open-policy-agent/opa/main/docs/docs/policy-testing.md).
- The pass on a hand-over: [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.txt) (earlier agents named in it do not decide access,
  so the limit is carried in the new pass's scope).
- Sorting first, then a specialised step: [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents).
- Names and prices: [span definitions](https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/model/gen-ai/spans.yaml), [price list](https://platform.claude.com/docs/en/about-claude/pricing).

## First month in real use

Put the check beside the normal tests and let it only report. Read each break together with the
security team and the team that asked. Make it binding when a month has passed without a false alarm.
Every change is one setting, and the setting before it is kept.

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with its own script |
| API | Python 3.11, FastAPI, Uvicorn |
| Tools and passes | MCP Python SDK 1.30.0, PyJWT 2.15.1 |
| Data and tests | YAML and JSON files, pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/agent-platform-promise-check
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m promisecheck
```

Open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, nothing about a visitor is kept, no token or key on the page.
- **Limits:** made-up tools and a list of six people stand in for real systems and sign-in.
- **Limits:** the check proves nothing beyond its requests. Leaks through timing or cost are not tested.
- **Limits:** no model reads tool results, so promise 4 only shows that returned text starts no call.
- **Limits:** token counts are estimated from text length.
- **Speed:** 1.0 to 1.5 s a check on one core, 2.2 to 3.2 s on half a core; under 70 MB of memory after all six checks.
- **Tests:** usual tests, traps, API; `python tools/run_faults.py tools/faults.json` for the faults.
- **Assumed:** the architect decides before a change ships.
- **Left out:** chat, free-text changes, a security score, charts, sign-in.
- **Choice:** replay requests on a fresh platform. Not taken: guessing the effect by reading the change.
- **At ten times the size:** pairs grow with the square of people, so test one per distinct rights and record.
- **Data location and duties:** no real personal data. Real traces and stored answers would need access and deletion rules.
