# Enrollment Cutover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://enrollment-entitlement-cutover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A training business is replacing the old system that says which student may open which course.
This desk compares the old system with its replacement, says which side is wrong, and shows what
still holds back the switch.

**Live demo: [enrollment-entitlement-cutover-desk.demo.tanglement.ai](https://enrollment-entitlement-cutover-desk.demo.tanglement.ai)**

The orders, students and records are invented.

![Records where the old system and the new service disagree](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enrollment-entitlement-cutover-desk/docs/main.webp)

## Try it

1. On the **Parity** tab, press **Replay legacy against the new service**. It compares 61 records: parity 88.5%. Four differences are faults in the new service, three in the old system, and one is only a time zone.
2. Click the row for Chen. You see the orders, including a 30-day extension. The old system applied it and the new service did not.
3. Open **Cutover plan**. Of six waves, four are blocked, one is waiting and one needs sign-off. The last cuts over in week 19.
4. Set **Engineers** to 2 and press **Plan the waves**. The last cutover moves to week 22.
5. Press **Write leadership note**. When a model server sends back a model's draft, you see it and whether it passed the check. With no server set, you see why no model was used.

## Screens

| Screen | What it does |
|---|---|
| Parity | Lists the records that differ, with the verdict and its cause |
| One student | A named student's orders beside the old record, the new record and the expected one |
| Cutover plan | Orders six waves and shows status, weeks and a rollback line for each |
| Eval | Scores the classifier on labelled cases, next to a plain field comparison |

## How the AI is kept honest

- **The model does not judge the records.** Code builds the expected access from the orders. A model is only asked to word a status note. The labels have limits: some causes are inferred from a student's whole order history, and a missing sign-in link on an otherwise correct new record hides a wrong old one.
- **Listed defects hold their waves.** Four of the six waves are blocked while a cause on their fixed list is open. This is a status on a plan: nothing is switched, and the rollback flag it names is only text.
- **A cutover does not land in the freeze.** A date inside the window moves to the week after it. The work before that date can still overlap the freeze. Waves run one after another, and engineers beyond four change nothing.
- **A draft is checked for digits and some ids.** A run of digits that is not in the facts rejects it, as does an unknown id like C7 or s03, and "block" must appear while a wave is blocked. A right number used wrongly passes, as do "19/4", "C61", numbers in words, people's names and "unblocked". A rejected draft that has text is still shown, marked as rejected.

![The cutover plan with blocked waves and a freeze window](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enrollment-entitlement-cutover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Invented orders and records] --> R[Entitlement rules]
  R --> P[Parity classifier]
  D --> P
  A --> P
  P --> W[Wave planner]
  W --> F[Facts for the note]
  F --> M[Model server, optional]
  M --> C[Draft check]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page |
| State | Held in memory |
| AI | An optional model server, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/enrollment-entitlement-cutover-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m eecd.evaluation
uvicorn eecd.api:app --port 8080
```

For model text, set `LLM_GATEWAY_URL` to the base address of a server that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Rules:** refunded and cancelled orders grant nothing, an extension adds days to the named course if the buyer holds it, and a bundle grants each part.
- **Privacy:** there is no sign-in. The model receives counts, causes and plan figures, not student names.
- **Model failures:** with no server set, a refused connection, an HTTP error or the offline tier, the page says why there is no draft. Some other faults, such as a reply that is a web page or has a null answer, leave the request unanswered, and the page gives up after about four minutes.
- **Data:** 61 compared records, from hand-written and generated orders. The differences between the systems are planted by hand.
- **Eval:** `python -m eecd.evaluation` runs 12 labelled cases, written alongside the rules. The plain comparison it is scored against treats different date formats as a difference.
- **Tests:** 9 tests cover the rules, the verdicts, the plan, the draft check and the API.
- **Not included:** a database, real legacy or new systems, moving data, or switching traffic.
