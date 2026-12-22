# psap-ops-automation-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://psap-ops-automation-lab-demo.tanglement.dev

![automation lab screen](docs/screenshot.png)

A company that sends data to 911 centers gets support tickets from them every day, and staff time goes into the same fixes. This tool finds the routine work that costs the most hours, tests an agent on past tickets, and ships it only if it did nothing unsafe. The centers, tickets and numbers are invented.

## Try it

1. Press **Reset demo**. Under **1. Find the target**, work is ranked by routine hours. Training requests take the most total time, but none of it is routine.
2. Press **Run shadow test** with no safety guards ticked. You see 18 unsafe actions, 52% agreement and 3.1 hours saved, and **Ship this automation** is disabled.
3. Tick all three **Safety guards** and press **Run shadow test** again. Unsafe actions drop to 0, agreement is 96% and 5.7 hours are saved.
4. Press **Ship this automation**. **Release 1: 5.7 hours a week** appears, with a summary a non-engineer can read.
5. Press **T-101** in the table, then **Ask the model about this ticket**. The person who handled this repeat lockout escalated it, and the rules would not. You see what the model proposed, which action wins and why.

## Why it is built this way

- Targets are ranked by routine hours, not total hours, because work a person must do anyway cannot be saved.
- The agent is replayed against what a person did on each ticket before it touches anything. Unsafe actions must be zero, whatever the hours.
- The batch test uses rules, so the same settings give the same score. The language model handles one ticket at a time, and the more careful of the two wins.
- The server recomputes the gate on **Ship**. The disabled button is only a convenience.

## Technical details

- Python 3.11 and FastAPI (`/docs`). React 18 and TypeScript, built with Vite. One Docker image.
- `src/opslab/agent.py` holds the agent, guards and score. `model.py` calls an OpenAI-compatible endpoint set by `LLM_GATEWAY_URL`; without it the rules answer alone.
- Tests: pytest covers the ranking, each guard, the ship gate and the model checks. Vitest covers the screen logic.
- Not included: sign-in, a real ticket system, real actions. Shipped releases are kept in memory and shared by visitors.

```sh
docker build -t psap-ops-automation-lab . && docker run -p 8080:8080 psap-ops-automation-lab
```
