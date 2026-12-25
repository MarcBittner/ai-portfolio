# An AI helper for security incidents that cannot contain anything itself

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cyber-incident-commander-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

The person running a security incident has to find out what happened, decide what to shut
off and explain it afterwards. In this app an AI agent picks which log to read next, while
containment waits for a person in the right role.

**Live demo: [cyber-incident-commander-desk.demo.tanglement.ai](https://cyber-incident-commander-desk.demo.tanglement.ai)**

The company, its logs and its incidents are invented. No action touches a real system.

![An incident with its severity, timeline and proposed containment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cyber-incident-commander-desk/docs/main.webp)

## Try it

1. A leaked build key incident is already open. Press **Agent: next step**, then **Run the rest**. Severity becomes SEV1 and a notification clock appears.
2. Read the timeline. One log line tries to tell the assistant to close the incident; it is flagged.
3. Under "Containment", choose "AI agent" and press **Approve** on "Disable the access key". It is refused. Choose "Incident commander" and approve.
4. Press **Try to alter the evidence**, then **Write postmortem**.
5. Open **Board report**, then **Check the checks**.

## What it does

The page has three tabs.

- **Incident:** three samples with evidence, a timeline, severity and a postmortem. Serious ones propose containment.
- **Board report:** 16 invented closed incidents by region, with an optional board note.
- **Check the checks:** labelled incidents and scripted bad drafts run against the code.

## How the AI is kept honest

- **The agent picks what to read.** It chooses from log sources that only read sample data, and a containment approval under its role is refused. Roles are chosen on the page with no sign-in, so this shows the rule, not access control.
- **Severity comes from code.** Fixed rules work on labels attached to the sample evidence. They do not read severity from raw log text.
- **Flagged log text stays out of the prompt.** Lines matching a short list of instruction phrases are left out of what the model is sent. A reworded instruction is not caught.
- **The summary gets a limited check.** A model draft that cites no evidence is replaced by a code summary. The check on figures is loose, so a wrong number can pass.

![The evidence check catching an edited copy](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cyber-incident-commander-desk/docs/after.webp)

The evidence items are hashed into a chain, so an edit to an item's text shows up. Someone able to rewrite the whole chain could recompute the hashes.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Collectors on sample data] --> H[Hashed evidence]
  H --> R[Severity and proposals] --> P[Approval by role]
  A -.optional.-> M[Model gateway] --> K[Draft checks]
  H --> K
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file |
| Model | Optional, through a gateway set with `LLM_GATEWAY_URL` |
| Data | Invented incidents in the code; open cases in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
python -m ircmd.evaluate
uvicorn ircmd.api:app --port 8080
```

## Technical details

- **Without a gateway:** the agent follows a fixed playbook order and summaries are written by code.
- **Approvals:** disabling the key needs the incident commander. Revoking sessions, isolating a host and blocking an address also allow the operations lead.
- **Cases:** held in memory, the newest 500. A restart clears them.
- **Notification periods:** illustrative; a real determination belongs to legal.
- **Not included:** real log collectors, real containment and authentication.
