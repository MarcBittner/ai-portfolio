# Pump Fault Work Order Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pump-fault-work-order-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

On a night shift, one operator gets a pump alarm and has to decide what is wrong and what job to
raise. This desk reads the sensors, the connected equipment and the maintenance records, then
drafts a work order. A person approves or rejects it.

**Live demo: [pump-fault-work-order-agent.demo.tanglement.ai](https://pump-fault-work-order-agent.demo.tanglement.ai)**

The plants, readings, records and costs are invented.

![A diagnosed pump, with sensor charts, possible causes and the draft work order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pump-fault-work-order-agent/docs/main.webp)

## Try it

1. Press "Diagnose P-101A". The likely cause is a blocked suction strainer. Below it are five sensor charts and a draft work order that starts with the standby pump.
2. Press **Approve work order**, then **Technician confirmed the fault**.
3. Press "Diagnose P-205B". Type a reason in **Why is it wrong?** and press **Reject**.
4. Open **Plant summary**. It shows a net value of $245,500 from the confirmed job, and your reason under **Field feedback for the product team**.
5. Choose **Example chemical plant, utilities** in **Site**, open **Alarms** and press "Diagnose P-412". The readings do not point to one cause, so the draft asks for an inspection and orders no parts.

**Reset demo** clears the reviews.

## What it does

- **Alarms** shows the alarms of a site, and the diagnosis and draft for the one you open.
- **Plant summary** counts how drafts were used, lists the feedback and adds up the confirmed value.
- **Add a site** shows the JSON file that describes a plant, and tests an edited one without saving it.

## How the AI is kept honest

- **The model only words the handover note.** Fixed code reads the trends, scores the causes, and writes the steps, parts and permits. The scores come from three hand-written fault patterns, so a fault outside them can be missed or read as one of the three.
- **The note is checked before it is shown.** The check looks for tags and numbers that are not in the facts sent to the model, and misses some. A note that fails is replaced by a fixed template, and the screen gives the reason. The check does not read meaning. In a test, a note calling the faulty pump healthy got through, so compare it with the charts.
- **A cause needs a clear lead.** It has to score at least 70% and be 20 points ahead of the next one. If not, the draft asks for an inspection. The score measures fit with a pattern and is not a probability.
- **Value waits for a technician.** A job counts only after a person approves it and the fault is confirmed. The amount rests on an assumed cost per hour, and on the pump failing without the repair.

![The plant summary, with the confirmed value and the feedback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pump-fault-work-order-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Operator] --> W[React page]
  W --> A[FastAPI app]
  P[Site file: equipment, sensors, records] --> S[Five fixed steps]
  A --> S
  S --> O[Draft work order]
  S --> M[Language model writes the note]
  M --> C{Note passes the checks?}
  C -->|yes| N[Note shown]
  C -->|no| T[Fixed template shown]
  O --> H[Person approves or rejects]
  H --> L[Plant summary]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | React 18 and TypeScript, built with Vite |
| Search | BM25 over the records, written in the project |
| Model | Optional chat endpoint at `/v1/chat/completions`, sent no key or model name |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node.js 22. Run from this folder.

```bash
cd web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m pumpdesk
```

Then open http://localhost:8080. Without a model, the fixed template writes the note and the rest works the same.

## Technical details

- **Five steps, one order:** connected equipment, sensor trends, records, causes, draft. The page lists what each step returned.
- **Trends:** the last 12 hours are compared with the first 72 of a seven-day history. Changes smaller than four times the sensor's noise setting count as steady.
- **Connected pumps:** readings from directly connected equipment are included, so a fault on a standby pump can be blamed on the pump you opened.
- **Model settings:** set `LLM_GATEWAY_URL` to use a model. A refused connection, or eight seconds of silence, leads to the template. A reply of the wrong shape can give an error instead.
- **Storage:** reviews stay in memory, are shared by all visitors, and are lost on restart.
- **Tests:** four alarm cases, the note check, the approval and value rules, site files and chart scaling. The readings and the rules were written together, so the tests say little about accuracy in a real plant.
- **Not included:** a link to a real plant data or maintenance system, sign-in and saved history.
