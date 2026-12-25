# Session theft containment desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://session-theft-containment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security engineer on call finds that someone copied a signed-in session and uses it from another
machine. Ending that session is not enough. The intruder may also have the password, a phone of their
own, an app that reads mail, or a rule that forwards it. This desk lists what they still have, removes
it only after approval, and keeps the incident open until each listed item is confirmed gone.

**Live demo: [session-theft-containment-desk-demo.tanglement.dev](https://session-theft-containment-desk-demo.tanglement.dev)**

The accounts, events and systems are invented.

![The incident after Investigate: what the attacker still has, with evidence and one action for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/session-theft-containment-desk/docs/screenshot.png)

## Try it

1. Press **Investigate**. The table **What the attacker still has** shows six items, each with its evidence and one action to remove it.
2. Leave the boxes ticked and press **Approve selected actions**. Each row reads **Approved**. Nothing has run yet.
3. Press **Run containment**. The mail system does not answer, so its row reads **Unknown: no reply**. Now press **Close incident**. The desk refuses and names what is not confirmed.
4. Press **Check live state and retry**. The desk reads each system and sends only the mail step again. Each row reads **Confirmed gone**.
5. Press **Close incident**. The **Incident write-up** lists what was removed and what people still have to do. **Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| Detection rule | Fires when one session is used on a second device from a non-company address within 60 minutes |
| What the attacker still has | Lists each item with its evidence, target, action and live state |
| Investigation summary | Says what happened, and whether a model or fixed rules wrote it |
| Evidence timeline | Shows the events, with text from outsiders marked |
| Audit trail | Records approvals, requests, lost replies, read-backs and refused closes, with the time |

## Why it is built this way

- **An accepted request is not proof.** An item counts as gone only after a separate read of the system. The read covers the items in the list, so something the intruder added later needs a new investigation.
- **A retry reads first.** A change that worked but lost its reply is not sent again. Here a person starts the retry; the desk does not repeat it by itself.
- **Approval covers the ticked actions only.** Approval makes a permit for one action on one target, and the simulated systems refuse a write without it. One person can approve and run, because the demo has no sign-in.
- **The way in is closed before the session is ended.** The extension that could copy a new sign-in goes first. The steps still run if an earlier one gets no reply, so the order alone is no guarantee.
- **A model may word the summary, not choose the actions.** Code rejects a summary that cites a missing event, names an address its evidence lacks, skips an item or calls the activity benign. It does not check the meaning of each sentence.

![After the guided path: the write-up, and six items confirmed gone](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/session-theft-containment-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page in the browser] --> A[FastAPI]
  A --> R[Detection rule and plan]
  A --> D[Desk: approval, sending, closing]
  D -->|permit for one action and target| T[Simulated endpoint, identity and mail systems]
  T -->|separate read| D
  A -->|events| M[Model behind LLM_GATEWAY_URL]
  M -->|summary| C[Checks in code]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Front end | HTML, CSS and JavaScript, no build step |
| Model | An OpenAI-compatible address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
python -m containdesk
```

Then open port 8080. Or use the container:

```bash
docker build -t session-theft-containment-desk .
docker run -p 8080:8080 session-theft-containment-desk
```

## Technical details

- **Files:** `evidence.py` holds the events and the detection rule. `tenant.py` simulates the systems and the lost reply. `desk.py` holds approval, retry and closing. `ai.py` checks the model.
- **Model settings:** `LLM_GATEWAY_URL`, and if needed `LLM_MODEL` and `LLM_API_KEY`. If the model fails, takes longer than 15 seconds or its summary is rejected, fixed rules write the summary and the page says why.
- **State:** each browser tab has its own incident, held in memory. A restart of the server puts it back to the start.
- **Tests:** the detection rule and a similar case that must not fire, the owner's own app left alone, approval, permits, lost replies, a system that stays down, the model checks and two visitors at once.
- **Not included:** real vendor APIs, sign-in, a second approver, saved history and isolating the Mac. The permission names are shown for the reader; they are not granted by a real system.
