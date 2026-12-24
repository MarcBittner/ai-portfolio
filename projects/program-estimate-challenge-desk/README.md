# Program Estimate Challenge Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://program-estimate-challenge-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A director of a radio and engineering division gets five cost estimates from five program managers and must send one profit
forecast up. A hopeful estimate is usually found out too late. This desk tests each one against what the same work has cost
so far, shows what the gap does to this quarter, and writes the forecast once every gap has an answer.

**Live demo: [program-estimate-challenge-desk-demo.tanglement.dev](https://program-estimate-challenge-desk-demo.tanglement.dev)**

All programs, managers and figures are invented.

![The division screen: the managers report 1.48 million dollars, the record supports a loss](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/program-estimate-challenge-desk/docs/screenshot.png)

## Try it

1. The managers report $1.48M for the quarter. The record says -$288k. Next to **Call first**, press the blue **Open** button for **North Sector Tower Refresh**.
2. The manager says the 22 tower sites left will cost $200k each. The 7 earned this quarter cost $280k each. Press **Use the record** there and under **Radio coverage tests**, and watch the row **Yours**.
3. Under **Extra fiber runs at six sites**, set **How sure are you that it will be signed?** to 90. The advice turns from stopping to going on. Set it back to 50 and press **Stop until signed**. The program now stands at -$1.21M for the quarter.
4. In the figures below, change **Manager's cost to go, $** for the tower sites and press Enter. The decision you made on the old figure opens again. Decide it again.
5. Open **Forecast note**. It lists what is still open. Once every item is decided, it gives the text to send.

## Screens

| Screen | What it does |
|---|---|
| Division | Profit this quarter three ways: the managers', the record's and yours. Names who to call first and the most urgent notice |
| Program estimate | Each estimate gap with the question to ask, unsigned work, the funding or ceiling notice, and the figures to edit |
| Forecast note | The text to send up, held back while an item is open |
| Your figures | Paste or load your own table, with faults named by line and column |

## Why it is built this way

- **The test uses recent cost, not the average.** The cost of each unit comes from this quarter when at least 3 units were earned in it, else from the whole job. In the sample the console work averages $60k a position, but this quarter it cost $48k, so its manager is right to plan $50k. A gap is raised when it is at least 10% and $50k. Work with fewer than 3 units done is marked too early to test, and the manager's figure is taken as it is.
- **The same gap means different money under each contract type.** On fixed price a gap comes out of profit, and an expected loss is booked in full now. On cost plus the fee stays and is earned more slowly. On time and materials more hours add profit until the ceiling.
- **Unsigned work has a price for stopping.** Going on is worth it only when the chance of a signature is above 1 minus stop cost divided by cost to go. The chance itself is your guess.
- **A decision belongs to the figures it was made on.** When one of those figures changes, the decision stops counting and the item is open again. The note waits for it.

![Decisions on the tower program, with the unsigned work still open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/program-estimate-challenge-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[Sample, pasted table or file] --> C[csv.ts checks each row]
  C --> R[rules.ts: test, money and notice rules]
  D[Your decisions] --> R
  R --> S[Division and program screens]
  R --> N[note.ts: notice and forecast note]
  D <--> L[(Browser storage)]
  F[FastAPI] -->|built files and /health| S
```

## Stack

| Layer | Choice |
|---|---|
| Rules and screens | TypeScript, React 19, Vite |
| Server | Python 3.11 with FastAPI and Uvicorn, for the built files only |
| Tests | Vitest for the rules, pytest for the server |

## Run it

With Docker, from this folder. Then open http://localhost:8080.

```bash
docker build -t program-estimate-challenge-desk .
docker run -p 8080:8080 program-estimate-challenge-desk
```

The tests need Node 22 and Python 3.11:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** the rules run in the browser. Figures and decisions stay in its storage and are not sent to the server. Two visitors do not see each other's work. **Reset sample data** clears it. Two tabs share it; the last change wins.
- **Units in progress** count as half (the 50/50 rule).
- **Notices:** `FAR 52.232-22` asks for one 60 days before cost passes 75% of the money allotted, and `FAR 52.232-7` 30 days before billing passes 85% of the ceiling. Dates use a constant monthly cost.
- **Limits:** revenue rules are simplified. There are no award fees, options, indirect rate changes or delay damages. Work without units, such as pure management hours, needs a made-up unit. The controller has the last word.
- **Tests:** the expected numbers were worked out by hand, among them each contract type, the notice dates, the break-even chance and the sample's totals.
- **Not included:** sign-in, a link to an accounting system, history over several quarters.
