# resolution-rate-replay-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://resolution-rate-replay-gate-demo.tanglement.dev

![main screen](docs/screenshot.png)

An engineer is putting an AI support agent to work for a client and has to show that it solves enough tickets to be worth switching on. Counting closed tickets is not enough, because a ticket closed with the wrong refund looks like a success. This demo replays past tickets against the agent's workflow, shows why each wrong one went wrong, and only lets a change go live when it is right often enough and loses no money. All tickets, orders and amounts are invented.

## Try it

1. Press **Reset sample data**. The top reads **Not ready to go live: the agent closes 47% of tickets, only 27% correctly**, with **$72.97** sent wrongly. Press **T-101**: the refund call timed out, the agent tried again, and the client paid twice.
2. Press **Try the shortcut: approve every refund**. Closed rises to **80%**, above the target of 70%, but only **47%** are right and **$174.96** is sent wrongly. The button also ticks the app store and cancel article fixes, which shows that more coverage does not make up for no policy check.
3. Press **Go live**. It is refused, and the reasons name the money, the rate and the two tickets that used to work (**T-110**, **T-111**).
4. Press **Fix the four causes**. Closed correctly is **73%**, wrong money is **$0.00**, and **T-101** now shows one refund because both attempts carry the same request key.
5. Press **Go live**. **Version 2 is live.** Press **T-101**, then **Draft customer reply** to get a reply, with a line saying whether a model or a fixed rule wrote it.

## Why it is built this way

- Each ticket carries the outcome the support lead agreed on. A closed ticket counts only if it matches, so the rate cannot be raised by approving more.
- The server replays the tickets again when you press Go live. It does not trust the numbers on the screen, and it refuses if someone else changed the live version first.
- A change may not break a ticket the live version gets right, so fixing one problem cannot quietly cause another.
- A language model may word the customer reply. Code rejects it if it names an amount that was not refunded or promises a refund nobody sent.

## Technical details

- Python 3.11 and FastAPI. One static page, no build step, no database. State is held in memory.
- `agent.py` is the workflow, `systems.py` stands in for the client's order and refund APIs (including timeouts and a second response shape), `gate.py` replays and judges.
- The workflow sorts tickets with fixed keyword rules, so two replays give the same result. No model takes part in the replay.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint used only for the reply. Without it, or when it fails or fails the check, a rule-based reply is shown.
- Tests cover the double refund and its fix, a refund system that stays down, the go-live gate, the reply checks and a stale publish.
- Not included: sign-in, real help desk or payment connections, more than one client. Visitors share the live version until **Reset sample data**.

```sh
docker build -t resolution-rate-replay-gate . && docker run -p 8080:8080 resolution-rate-replay-gate
```
