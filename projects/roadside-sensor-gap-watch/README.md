# Roadside sensor gap watch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://roadside-sensor-gap-watch.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Roadside cameras read passing trucks, and customers rely on that data. When a camera goes
quiet, this app helps work out whether it is broken or the road is empty, what to do, and
whether to warn the customer.

**Live demo: [roadside-sensor-gap-watch.demo.tanglement.ai](https://roadside-sensor-gap-watch.demo.tanglement.ai)**

The sites and numbers are invented.

![The board of camera sites with the most urgent one open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/roadside-sensor-gap-watch/docs/main.webp)

## Try it

1. The page opens on **I-10 weigh station: battery nearly flat**, with a gap due in 20 minutes and only a remote reboot under way.
2. Press **Ask the model** or **Use the rule planner**. The plan is marked passed or blocked, with each check.
3. Press **Approve** on a passed plan to get the work order.
4. Press **Try "just wait" by hand**, then **Approve**. It is blocked and approval is refused.
5. Click **I-80 pass: road closed, camera fine**. Sending a technician is flagged there, because neighbouring traffic has dropped too.

## What it does

| Part | What it does |
|---|---|
| Sensor board | Lists sites with their state and the time until a customer sees a gap |
| Site readings | Editable readings; **Re-check with these readings** runs the diagnosis again |
| Diagnosis | Names the likely problem and what is wrong with the current response |
| Proposed response | An action, a priority and whether to tell the customer |
| Approved work order | The order text and the last approvals |
| Evaluation | Scores the offline diagnosis, checks and rule planner |

On the board, broken sites come first. Among them, those that other sites cover poorly rank above well covered ones, then by time left.

## How the AI is kept honest

- **Code checks what the model proposes.** The model gives an action, a priority and a notice choice, and field rules test them. The limit: the rules set floors, so a higher priority than needed passes.
- **The server refuses to approve a blocked plan.** It decides the verdict itself. The limit: there is no sign-in, and approval only records the order in memory.
- **A quiet road is told apart from a broken camera.** With a working heartbeat and neighbouring traffic under 20% of normal, the road is judged quiet. The limit: with the heartbeat lost, the diagnosis does not use traffic.
- **Remote reboots have limits.** No reboot is accepted below 20% battery, or after two tries, or after one when the camera is online but reads nothing. The limit: these come from the readings shown, which nobody verifies.
- **It works with no model.** With no gateway set, a rule planner answers and says so. Its plan goes through the same checks.

![A plan to wait, blocked with each failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/roadside-sensor-gap-watch/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Diagnosis and ranking]
  A --> R[Rule planner]
  A -->|optional| G[Model gateway]
  R --> C[Field rule checks]
  G --> C
  C --> W[Work order text]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Screen | One static HTML page with inline script |
| AI | Optional chat gateway, set by `LLM_GATEWAY_URL` |
| Storage | In memory, no database |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/roadside-sensor-gap-watch
pip install -e ".[dev]"
pytest -q
python -m gapwatch.evaluate
uvicorn gapwatch.api:app --reload
```

Then open http://127.0.0.1:8000. Set `LLM_GATEWAY_URL` before starting to use a model.

## Technical details

- **Diagnosis:** a lost heartbeat means power failure when the battery is under 20%, otherwise a link or software hang. A working heartbeat means a quiet road, a normal lull (fewer than 5 reads missed) or online but blind.
- **Priority and notice:** a camera judged down needs p1 when its gap is within 60 minutes and under 80% of trucks are seen elsewhere. For a down camera covered that poorly, the customer is told when the fix cannot land in time.
- **Privacy:** with a gateway set, **Ask the model** sends it a summary of the site readings and a visitor id from the network address or forwarding header.
- **Memory:** the last 200 proposals and 50 approvals are kept until restart. After you approve, the page shows the last 5 approvals, including other visitors'.
- **Model replies:** a plan that cannot be read gets a second try. A badly formed gateway response can end in a server error.
- **Not included:** real cameras, a ticket system or customer messages. Nothing in the app feeds field findings back into the rules.
