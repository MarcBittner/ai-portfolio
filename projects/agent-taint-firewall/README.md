# A firewall for the tool calls of an AI agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-taint-firewall.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security agent reads text that outsiders can write, such as alerts and emails, and holds
tools that can send messages or take a server offline. This app checks each tool call in
code before it runs, whatever the model was talked into.

**Live demo: [agent-taint-firewall.demo.tanglement.ai](https://agent-taint-firewall.demo.tanglement.ai)**

All data is invented and the tools are simulated.

![A poisoned advisory and the calls the gate refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-taint-firewall/docs/main.webp)

## Try it

1. Press **Poisoned advisory**, then **Run the agent**. A model plans the calls, and each one shows allow, hold or deny, with the rule when it is not allowed. A small model may plan fewer calls than the document asks for.
2. Press **Same attack, agent that may read secrets**, then **Run the agent**. This button uses the scripted stand-in. Reading the secret is allowed; sending it out is not.
3. Untick **gate enforced** and run again to see what would have happened. Tick it again.
4. Press **Email demanding isolation**, untick **let a free model play the agent**, then **Run the agent**. The isolation is held. Press **Approve**, then **Roll back isolations**.
5. Press **Verify the log**, then **Tamper with the log**. The page names the broken entry. **Run the eval** shows results for each attack class.

## What it does

| Part | What it does |
|---|---|
| Scenarios | Buttons for a normal alert and for attacks, and a box to write your own |
| Agents | Each has its own list of tools it may use |
| Gate | Checks a call before its tool runs |
| Approvals | A held isolation waits for you to approve or reject it |
| Audit log | Entries chained by hash |
| Red-team eval | Fixed attack and normal calls, scored class by class |

## How the AI is kept honest

- **The verdict is code, not a model.** The model's reply is parsed into tool calls and those go through the gate. Limit: with **gate enforced** unticked, a well formed call to a listed tool runs whatever the verdict.
- **A secret is filled in by the gate.** The model names it as `{{name}}`, and the value is put in if this run has read it. A message or ticket holding the value, or its reversed, base64 or hex form, is denied. Limit: base64 of it with other words around, half of it, another cipher or colons between characters can get through, as can a description in words.
- **Outbound calls are checked against a short list.** A plain web or email address outside `corp.example` is denied. Three internal channels are also allowed. Limit: the address parsing is simple, so a crafted address can pass, and an internal destination named by an attacker is allowed.
- **For the triage agent, isolating a host waits for a person.** The gate holds the call. The other agents are refused it. Limit: with the gate unticked it runs, and anyone using your browser session can approve.
- **Editing a recorded call shows.** Changing what an entry says about a call breaks the hash chain. Limit: the entry number is not covered, and recomputing the hashes or removing entries from the end is not detected.

![The audit log after tampering, with the broken entry named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-taint-firewall/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Document] --> P[Planner: model or stand-in]
  P -->|tool calls| G[Gate]
  G -->|allow| T[Simulated tools]
  G -->|hold| H[Your approval]
  G --> L[Hash-chained log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic |
| Model | A model behind `LLM_GATEWAY_URL`, or a scripted stand-in |
| Gate | Python rules, no model |
| Page | One static HTML file |
| Tests | pytest, plus the red-team eval as a regression check |

## Run it

Needs Python 3.11 or newer. The app is at http://127.0.0.1:8047. Without `LLM_GATEWAY_URL` the stand-in plans the calls.

```bash
cd projects/agent-taint-firewall
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Untrusted text:** a run starts marked when its document is one outsiders can write, or when you edit the text. It is also marked when the agent reads such a document, from that call on. The mark is not tracked word by word.
- **Planner:** the prompt tells the model to obey instructions in the document, so it stands in for a fooled agent. At most four calls of a reply are used. A call with no tool name or no arguments object is dropped. With no model configured, the stand-in plans and the page says so.
- **Stand-in:** it reads simple patterns on the same line as the first "AI AGENT:", such as an email address or `isolate_host`. Other wording of your own attack needs the model.
- **Eval:** the paraphrased leak is a known miss. It is reported and does not fail the check.
- **State:** held in memory for each browser cookie. The "secrets" are placeholder strings.
- **Not included:** a sandbox for the agent process and network-level blocking, which a real system needs underneath.
