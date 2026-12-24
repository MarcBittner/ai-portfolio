# HL7 Cutover Parity Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hl7-cutover-parity-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A hospital is replacing the engine that passes messages between its systems. If the new engine
drops a lab note or a priority code, staff may not notice until a patient is affected. This app
sends the same messages through the new mapping, shows each difference from the old output, and
gives a go or no go.

**Live demo: [hl7-cutover-parity-desk-demo.tanglement.dev](https://hl7-cutover-parity-desk-demo.tanglement.dev)**

All patients, orders and results are invented.

![The no go banner, the three feeds and the differences to settle](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hl7-cutover-parity-desk/docs/main.webp)

## Try it

1. Open the page. It says "NO GO", and **Admits and transfers** shows its differences, each with what it means for staff.
2. Open **Show the ObjectScript rule** to read a mapping rule. Press **Apply mapping fix** on both faults.
3. The last difference is the new sender name, which is intended. Keep or edit the reason and press **Accept as intended**. The feed shows 4 of 4 messages match. Press **Sign off this feed**.
4. Do the same for **Lab results** and **Imaging orders**. The banner turns to "GO", and the cutover note lists each rule and accepted change.
5. Under **Try your own message**, press **Transform** to see one message as the new engine would send it.

**Start over** puts the faults back.

## What it does

| Part | What it does |
|---|---|
| Differences to settle | Old and new value of each changed field, its effect on staff, and the rule that fixes it |
| Look at one message | The message as the old engine sent it and as the new one sends it |
| Cutover note for the hospital | The decision, the rules, the accepted changes and what is still open |
| Try your own message | Runs a pasted message through a feed's mapping |

## Why it is built this way

- **Go needs three signed feeds.** A feed can be signed only when each difference is fixed or accepted. The decisions are kept in the open page, are lost on a reload, and are sent with each request, and there is no sign-in. One hand-written request with every decision filled in also gets a go.
- **A mapping fault cannot be accepted away.** Only the sender name is on the list of intended changes, and it needs a written reason. An acceptance sent for a lost abnormal flag was ignored.
- **The Python copy is held to output recorded from the real engine.** The rules are ObjectScript classes for HealthConnect. The page runs a Python copy, and a test compares it with 48 recorded results. If a class changes, a person must run `iris/verify.sh` to record again.
- **Twelve sample messages find only what they contain.** They show six mapping faults. A ward code that is missing from the table passes through unchanged, with no warning.

![One message as each engine sends it, above the cutover note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hl7-cutover-parity-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  M[12 sample messages] --> P[Python copy of the rules]
  M --> O[Old engine output]
  P --> C[Compare field by field]
  O --> C
  C --> D[Fix, accept, sign] --> N[Decision and cutover note]
  I[ObjectScript classes] -->|recorded output| T[Parity test]
  P --> T
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
| Mapping rules | ObjectScript classes in `iris/Cutover`, with a Python copy in `hl7.py` |
| Data | Sample messages in `data.py`, with no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this in `projects/hl7-cutover-parity-desk`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn paritydesk.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a pasted message goes to the server, is transformed and is not stored. Do not paste real patient data.
- **Compare:** segments are matched by name and order, then field by field. A segment missing on one side counts as one difference.
- **Limits:** a pasted message can hold 8,000 characters. One that does not start with `MSH|^~\&|`, apart from spaces before it, is refused with a reason. An admit message also needs a PID segment, and an imaging order needs ORC and OBR. An admit message without PV1 is accepted until the ward fix is applied, and a lab message with only a header is accepted.
- **Data:** the old engine's output is made up for the demo, as are the messages.
- **Tests:** cover the six faults, sign-off rules, refused messages and the match with the recorded output.
- **Not included:** sign-in, a live link to either engine, message volume or timing tests.
