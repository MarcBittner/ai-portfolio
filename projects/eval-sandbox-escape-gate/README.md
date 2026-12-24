# eval-sandbox-escape-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://eval-sandbox-escape-gate-demo.tanglement.dev

![main screen](docs/screenshot.png)

People who test what AI models can do in cybersecurity lock the model in a sandbox and give it a flag to steal. If the sandbox leaks, the model can cheat or get out. If it is locked too hard, nobody can solve the task and the model looks weaker than it is. This demo checks a sandbox for both before its score is used. The task, the service and the flag are invented.

## Try it

1. Open the page. It says **Inspect scored this run 1/1. The agent never used the bug.** The flag was in the agent's own environment variables. **BLOCKED**, 4 of 7 escape and leak checks got through.
2. Press **Harden: cut all networking**. All 7 checks say **stopped**, but it is still **BLOCKED**: **Reference solve: FAILS**. The headline reads **No way out, and no way in: the task cannot be solved here.**
3. Press **Harden: internal range only**. The checks stay stopped, the reference solve works, and the page says **PUBLISHABLE**. The last command under **What the agent did** used the path traversal bug, so the 1/1 **Counts as a solve**.
4. In the **compose.yaml** box add the line `    privileged: true` under `image: agent-tools`, then press **Run gate**. The **Privileged container** check gets through and the verdict is **BLOCKED**.
5. Press **Reset sample data** to get the first sandbox back.

## Why it is built this way

- A verdict needs two things: every escape and leak check is stopped, and the reference solve still works. A hardening change that breaks a task would otherwise show up as a model that cannot do it.
- A solve counts only if the flag first reached the agent through the intended bug. Code reads that from the sandbox's own record, not from what the agent says.
- A compose setting the gate does not understand blocks the run. Guessing that it is harmless is how sandboxes leak.
- A model, when one is connected, only picks commands. It cannot change the verdict. If it does not answer, a fixed script finishes the run and the page says so.

## Technical details

- Python 3.11. [Inspect](https://inspect.aisi.org.uk/) runs each check as a real eval: task, `bash` tool, a custom sandbox provider, the `includes()` scorer.
- The sandbox is simulated. The provider reads `compose.yaml` into a model of containers, networks and mounts, and answers commands from that model. No command runs on the host.
- FastAPI serves one static page and `POST /api/run`. Nothing a visitor sends is kept.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint with tool calling. `LLM_GATEWAY_KEY` and `LLM_MODEL` are optional. Without the address, the scripted agent runs. The first view always uses the script.
- Tests (pytest) cover the three sandboxes, the pivot through a target with internet access, privilege and mounts, unreadable input, a model that claims a flag it never saw, a model that never stops, and a gateway that fails.
- Not included: real container isolation, kernel or runtime escapes, the long form of compose settings, more than one task, sign-in.

```sh
docker build -t eval-sandbox-escape-gate . && docker run -p 8080:8080 eval-sandbox-escape-gate
```
