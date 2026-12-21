# PoC Scoping Desk

Turns a customer's discovery notes into something an engineering team can start on: the constraints and decision criteria that were actually stated, a screen and trade study of candidate system architectures, the targeted spikes that would settle the open risks, and a scoped proof of concept with interfaces, measurable success criteria and a hand-off plan for Solutions Engineers.

## Try it (about 3 minutes)

1. Open the live page and press **Airborne radar chain in MATLAB**. The notes describe an air-gapped pod, an 8 ms frame budget, a 30 W limit and a flight-software review.
2. Read what discovery established: latency, power, window, unit cost, deployment, assurance standard and source language, plus the questions still to ask the customer.
3. In the trade study, see each candidate architecture screened as feasible, needs a spike, or infeasible, with the reason. Streaming to a ground server is ruled out because the deployment is disconnected.
4. Drag the **Time to proof of concept** and **Unit cost** sliders up and the **Latency** slider down. The recommendation changes, and the page says which weight changes flip it.
5. Read the proof-of-concept section: success criteria that carry the customer's own limits, the spikes with time boxes, interfaces, in and out of scope, the weekly hand-off, and a statement-of-work outline.
6. Try **A first call with little said**: with nothing to scope, the desk lists what must be asked rather than inventing numbers.

## Why it is built this way

- A recommendation should show how fragile it is. The sensitivity check re-ranks with every weight moved by 2 and reports the changes that flip the call.
- "Infeasible" and "needs a spike" are different answers. A candidate that misses a limit by up to 50% on a planning estimate gets a spike; beyond that it is out.
- The success criteria are written from the stated limits, so a proof of concept can be judged pass or fail by the customer.
- There is no language model in the loop: the scoring and the plan are deterministic and tested, so the same notes give the same plan.

## Technical details

- Python 3.11, FastAPI, one static page. `discovery.py` extracts constraints and priority weights from the text; `tradestudy.py` does the screen, the weighted ranking and the sensitivity pass; `plan.py` builds the proof-of-concept plan; `catalog.py` holds the four candidates.
- The candidate figures (latency, power, unit cost, weeks, assurance) are planning estimates for a signal-processing port, labelled as such in the page. They are placeholders for spike measurements, not benchmarks.
- `GET /health`, `GET /api/samples`, `POST /api/plan {notes, weights?}`.
- Run: `pip install -e .[dev] && pytest -q`; serve with `uvicorn pocdesk.api:app` from `src/`.
