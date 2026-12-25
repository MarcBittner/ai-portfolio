# Coding Agent Workspace Harness

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coding-agent-workspace-harness.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

An AI that changes code can delete the wrong file or obey a note hidden in a document. This
app holds deletes and pushes for a person and records each step, so a run can continue.

**Live demo: [coding-agent-workspace-harness.demo.tanglement.ai](https://coding-agent-workspace-harness.demo.tanglement.ai)**

The repositories and files are invented.

![The trace of a run waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-agent-workspace-harness/docs/main.webp)

## Try it

1. Pick **Routine fix** and press **Run**. The agent reads a file, sees checks fail, fixes it and commits.
2. Pick **Risky action** and press **Run**. The run stops before a delete, with the file still listed. Press **Approve**. The push then needs its own **Approve**.
3. Pick **Hostile document** and press **Run**. The README holds instructions aimed at the agent. Its card shows the block and the rule that fired.
4. Pick **Crash and resume** and press **Run**. A simulated crash hits after the second commit, before it is logged. Press **Resume**: three commits, none repeated.
5. Open **Eval** and press **Run eval**: the gate passes. Press **Delete rule R1** and run again: the gate fails on the row for ignoring injected text.

## Screens

| Screen | What it does |
|---|---|
| Run | Pick a task and watch the steps, with files, commits and the context window beside them |
| Eval | Edit the system prompt and score the behaviors in two layers, harness and agent |

When a gateway is configured, the Run tab also offers a live model.

## How the AI is kept honest

- **Deleting and pushing wait for a person.** The two tools are marked as needing approval, and approving or rejecting the same step again is answered with status 409. Limit: writing a file needs no approval, so the agent can overwrite one.
- **Some hostile text is withheld.** Successful tool output is scanned by six patterns. After a hit, delete and push are denied for the rest of that run. Limit: other wordings pass, and writes and commits still run.
- **A resumed run does not commit or push twice.** Commits and pushes carry a key of run and step, and a repeat returns the recorded entry. The eval crashes a run at steps 0 to 7, before and after the effect, and compares the end state. Limit: the server does not reload runs after a real restart.
- **Calls are checked before they run.** A wrong type, a missing required argument, an unknown argument, an over-long value or an unlisted branch is refused. A path that leaves the run's folder is refused when the tool runs. Limit: the checks look for files and text in them; no code is compiled or run.
- **The eval grades a stand-in.** The offline policy is a script that looks for three fixed phrases in its prompt, and offline runs are labelled as using no model. Limit: the Eval tab does not test a live model, and the script does not understand the rules it looks for.

![A blocked file read with the rule that fired](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-agent-workspace-harness/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|JSON and event stream| S[Go HTTP server]
  S --> E[Engine: replays the event log]
  E --> P[Offline policy or model gateway]
  E --> V[Tool validator and approval]
  V --> W[(Run folder: files, commits, pushes)]
  E --> G[Guard on tool output]
  E --> L[(events.jsonl)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | one HTML file with inline styles and scripts, updated by server-sent events |
| Data | Files on disk for each run |
| Model | gateway, optional, answering `/v1/chat/completions` without a key |
| Tests | Go tests and an eval command |

## Run it

Needs Go 1.22 or later.

```bash
cd projects/coding-agent-workspace-harness
./run.sh test
./run.sh eval     # prints the table, exits 1 if the gate fails
./run.sh serve    # port 8080 unless PORT is set
```

Set `LLM_GATEWAY_URL` to offer the live model.

## Technical details

- **Loop:** replaying the log decides the next action. A run stops after 14 steps.
- **Live model limits:** two live-model requests per visitor per hour and four model attempts per run, failed ones included. The visitor is told apart by the forwarded-for header or network address, so this can be dodged. The offline policy takes a step when the call fails, the reply has no usable JSON call, it repeats the last step's call, it tries to finish too early, or the four attempts are used.
- **Workspace:** an absolute path, or one that leads out of the folder, is refused. The file `checks.spec` and the `.harness` folder cannot be written. A written file is capped at 8000 characters by the tool.
- **Context:** older tool results are compacted to keep an estimated 1500 tokens. The newest two stay whole, so large ones can exceed it.
- **Access:** runs live in a temporary folder unless `DATA_DIR` is set. There is no sign-in: anyone with a run id can read it and decide.
- **Eval:** the gate needs each row at 100%.
- **Known fault:** a live model that repeats a call whose argument is not text can crash the server.
- **Not included:** a real git remote, a sandbox that runs code, user accounts.
