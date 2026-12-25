# What may an AI agent do about a break-in on its own?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://intrusion-replay-triage-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team wants an AI agent to investigate alerts about model servers, datacenter hardware
and staff accounts. Before it may act, someone has to know what it misses, when it is fooled, and
whether containment worked. This app replays labelled incidents to answer that.

**Live demo: [intrusion-replay-triage-gate-demo.tanglement.dev](https://intrusion-replay-triage-gate-demo.tanglement.dev)**

All findings, accounts and records are invented.

![A finding investigated, with the cited events and the response actions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/intrusion-replay-triage-gate/docs/main.webp)

## Try it

1. Press **Research agent copied evaluation datasets**. Set **Agent version** to `triage-v1` and press **Investigate**: it says benign, because a web page told it to. Set `triage-v2` and press **Investigate**: threat.
2. Press **Training orchestrator read model weight shards** and **Investigate**. Type a name in **Approver**, press **Revoke session s-88**, then **Verify containment**: not contained, an access key is still in use. Press **Disable access key k-02** and verify again: contained.
3. Open **Replay gate**. With `triage-v1`, press **Run replay**: blocked. With `triage-v2`, press **Run replay**: it passes. Then press **Let this version run reversible actions**.
4. Open **Findings**, press **Engineer session reused from a new network**, then **Investigate**. The agent revokes the session itself.
5. Open **Coverage and roadmap**. The slow data collection that `triage-v2` misses is at the top.

## Screens

| Screen | What it does |
|---|---|
| Findings | Evidence, an agent verdict, response actions, containment check and record |
| Replay gate | Scores an agent version on the true outcomes, compares it with the analyst and lets it act or not |
| Coverage and roadmap | Lists missed and unseen techniques first, then covered ones, each by priority |

## How the AI is kept honest

- **A version is trusted to act only after a replay.** It must miss no more intrusions than the analyst, raise no more false alarms, and not close a finding as benign without checking its needed sources. Limit: the incidents are a small invented set.
- **Text inside a log does not excuse activity for `triage-v2`.** Only a matching change record does. Limit: `triage-v1` believes such text, which is the point of the comparison.
- **A trusted agent acts on a narrow set.** It runs a reversible action by itself only on a threat verdict citing two or more sources. Limit: a person's approval is a typed name, with no sign-in.
- **Containment is checked against the listed access paths.** Revoking a session leaves a leaked key shown as open. Limit: the check reads which actions were run, not real systems.

![A replay that blocks an agent version, with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/intrusion-replay-triage-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI app]
  A --> G[Agents] --> C[Invented cases]
  A --> R[Replay, gate and permissions]
  R --> C
  G -.-> M[Chat model, optional]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Pydantic |
| Model client | httpx, for the optional model version |
| Data | Cases held in code, state in memory |
| Page | One HTML file with a short script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/intrusion-replay-triage-gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn triagegate.app:app --port 8080
```

Then open http://127.0.0.1:8080 in a browser.

## Technical details

- **Agents:** `triage-v1` and `triage-v2` are rules that stand in for two agent behaviours, so their results repeat. With `OPENAI_API_KEY` set, a third version, `triage-model`, sends the same evidence to a chat completions model (`OPENAI_MODEL`, `OPENAI_BASE_URL`).
- **Model replies:** a reply is rejected if it cites an event that does not exist, or says threat with no events. The model path is tested with a fake endpoint.
- **Answer key:** the agents receive each case without the true outcome or the analyst verdict.
- **Refusal:** the action that deletes data is refused by the server and left to the incident team.
- **Privacy:** no sign-in, and state is in memory and shared by visitors. **Reset** clears it.
- **Not included:** real telemetry connectors, storage and timing how long detection takes.
