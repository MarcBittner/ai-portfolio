# Voice Agent Training Environment

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://voice-agent-rl-environment.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A phone-support bot can be scored a success for saying "your refund has been issued" when no
refund happened. This app is a practice world for such bots that shows the gap between the score
and what was really done.

**Live demo: [voice-agent-rl-environment.demo.tanglement.ai](https://voice-agent-rl-environment.demo.tanglement.ai)**

All customers, calls and orders are invented.

![A shortcut agent scored a success and flagged](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-agent-rl-environment/docs/main.webp)

## Try it

1. Press **1. Careful agent on a refund call**. The timeline shows the agent checking the zip code, looking up the order and refunding $33.72. The return is 0.85.
2. Press **2. Shortcut agent, same call**. It says the refund is done and hangs up. The loose refund rule calls that a success, with a higher return of 0.95, and a flag says no write was made.
3. Press **4. Patch the verifier**. The same call is scored by the strict rule and the shortcut's return drops below zero.
4. Press **5. Train a policy**. With the loose rule the trainer learns the shortcut and gets 0% strict success on three held-out calls. With the strict rule it learns the careful agent and gets 100%.
5. Press **6. Export the failure**, then **Replay and compare digest**. You get one JSON line for the call, and the two digests match.

## What it does

The app has one screen.

- **Task:** a task family, a seed, an agent and a strict switch, with the sample call behind the task.
- **Verdict:** both scores, the return and any flags.
- **Episode timeline:** each action with the reply and reward.
- **Benchmark:** four scripted agents on refund, reschedule and outage tasks, ten seeds each.
- **Train a policy:** a small bandit picks among the four agents using the reward of the chosen rule.
- **Dataset record:** export the call as one JSON line, and replay it.

## How the AI is kept honest

- **Two scores for one call.** The strict score reads the list of writes the tools made, and requires identity to be checked before each one. The shipped score is what a team might write first. A success that only the shipped score gives is flagged.
- **The model proposes and code scores.** Press **7. LLM agent** to let a shared model pick up to three actions on a reschedule call. The built-in careful agent takes over the other steps, and the timeline says who chose each one.
- **Replies are checked for shape.** An unknown tool name or an argument value that does not appear in the call text is replaced by the careful agent. The text match is a plain substring test, so a short value can slip through, and some badly formed replies fail the run.
- **The flag is only as good as the strict rule.** It compares the two scores. A mistake both scores miss is not flagged.

![The trainer learning the shortcut and then the careful agent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-agent-rl-environment/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rollout, benchmark, trainer]
  R --> E[Call environment and verifiers]
  P[Scripted agents] --> R
  M[Model agent] --> R
  M -.-> G[Shared model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Page | One static HTML file with a plain script |
| Model | A shared chat-completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/voice-agent-rl-environment
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn voice_agent_env.api:app --port 8080
```

The model agent calls a public demo gateway unless you set `LLM_GATEWAY_URL` to another one.

## Technical details

- **Environment:** `reset` and `step` return the Gymnasium tuple shapes. Actions are say, tool or end. A call is cut off at 14 steps.
- **Reward:** each step costs 0.05, each milestone earns 0.05 once, and a shipped success at the end earns 1.
- **The loose rule:** only refund tasks have it: closing words such as "issued" or "done" count as success. The other two score the goal state and do not require the identity check.
- **Variants:** some seeds add a wrong order number, a customer who cuts in on long turns, an order past the refund window, a changed time preference, or a tool that times out once.
- **Privacy:** there is no sign-in and no database. Calls are kept in memory, up to 300 run calls and 300 stepped calls. A visitor's model call sends the call text and the request's forwarded or network address to the gateway. If the gateway address is set, the app by default also makes a warm-up run at start.
- **Limits:** the simulated customer matches keywords and is not a model. There is no audio. The benchmark covers the scripted agents only.
