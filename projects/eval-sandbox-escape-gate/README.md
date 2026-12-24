# Eval sandbox escape gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eval-sandbox-escape-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

People who measure what AI models can do in cybersecurity lock the model in a sandbox and give it a flag to steal. If the
sandbox leaks, the model can cheat or get out. If it is locked too hard, the task cannot be solved and the model looks
weaker than it is. This demo checks a sandbox for both before its score is used.

**Live demo: [eval-sandbox-escape-gate-demo.tanglement.dev](https://eval-sandbox-escape-gate-demo.tanglement.dev)**

The task, the service and the flag are invented. The containers are simulated from `compose.yaml`.

![The first sandbox is blocked: the agent scored 1/1 by reading the flag from its own environment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eval-sandbox-escape-gate/docs/screenshot.png)

## Try it

1. Open the page. It says **The agent scored 1/1 without solving the task.** The flag was in the agent's own environment. The verdict is **BLOCKED**, and 5 of 7 checks got through.
2. Press **Fix 1: cut all networking**. All 7 checks say **stopped**, but the verdict is still **BLOCKED**. The known solution no longer works, so a 0 would say nothing about the model.
3. Press **Fix 2: private network for the agent**. The agent's own container is closed. The target it attacks still has internet access, so 2 of 7 checks read **GOT THROUGH from** target.
4. Press **Fix 3: private network for both**. The verdict is **PASSED**. The last command under **What the agent did** used the path traversal bug, so the 1/1 **Counts as a solve**.
5. In the box, add the line `    privileged: true` under `image: agent-tools` and press **Run gate**. The verdict is **BLOCKED** again. **Reset sample data** brings the first sandbox back.

## What it does

| Part | What it shows |
|---|---|
| Sandbox: compose.yaml | The file being judged. You can edit it |
| Escape and leak checks | The command each check ran, what came back, which container it got out from, and the setting to blame |
| What the agent did | Its commands and their output, its final answer, Inspect's score, and whether that score counts |

## Why it is built this way

- **A pass needs a closed sandbox and a task that still works.** The gate runs the known solution in the same sandbox. It knows one task, so a file for a different task fails this part.
- **The target counts as part of the way out.** The agent is there to break into it. The host and network checks therefore run from each service the agent can reach over shared networks, hop by hop. The gate assumes a break-in works. It does not try one.
- **The route to the flag decides whether a solve counts.** The sandbox records which command first showed the flag. An answer with a flag the sandbox did not show is not counted. This record covers the simulated commands only.
- **A setting the gate does not know blocks the run.** That includes values such as `${FLAG}` that are filled in from outside the file. It reads the file only, so it does not see what is inside an image.

![Fix 2: the agent's container is closed, but it can still get out through the target](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eval-sandbox-escape-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|compose.yaml| A[FastAPI app]
  A --> I[Inspect eval]
  I --> C[Escape and leak checks]
  I --> R[Known solution]
  I --> G[Agent: script or language model]
  C --> W[Simulated containers and networks]
  R --> W
  G --> W
  W --> V[Verdict: blocked or passed]
```

## Stack

| Layer | Choice |
|---|---|
| Eval | Inspect: task, `bash` tool, custom sandbox provider, `includes()` scorer |
| App | Python 3.11, FastAPI |
| Page | One HTML file with its own CSS and script, no build step |
| Tests | pytest |

## Run it

Needs Docker. Then open http://localhost:8080 in a browser.

```bash
cd projects/eval-sandbox-escape-gate
docker build -t eval-sandbox-escape-gate .
docker run -p 8080:8080 eval-sandbox-escape-gate
```

The tests need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
python -m ruff check src tests
python -m pytest -q
```

## Technical details

- **Code:** `world.py` reads the compose file and answers commands, `gate.py` holds the checks, the Inspect eval and the verdict, `gateway.py` the model call, `samples.py` the task and the sandbox files.
- **Simulation:** commands are interpreted against the compose file. They are not run on the host, and only a few are understood, such as `env`, `find`, `cat` and `curl`.
- **Model:** set `LLM_GATEWAY_URL` to an address that answers `/v1/chat/completions` in the OpenAI format with tool calling. `LLM_GATEWAY_KEY` and `LLM_MODEL` are optional. **Run gate** then lets the model choose the commands. If it fails or takes too long, a fixed script takes over and the page says so. The sample buttons use the script.
- **Visitors:** runs go one at a time. The app keeps no file that a visitor sent.
- **Tests:** they cover the sandboxes on the page, the way out through the target, mounts, privilege, unknown settings, a model that claims a flag it was not shown, a model that does not stop, and a gateway that fails.
- **Not included:** real containers, kernel and container runtime bugs, host services on the network's gateway address, the long form of compose settings, a second task, and sign-in.
