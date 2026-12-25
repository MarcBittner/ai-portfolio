# Intake notes to scheduling tickets, with private details held back

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://intake-handoff-redaction-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A clinic's front desk reads referral notes full of names, phone numbers and health details, then
types a booking request by hand. This app masks identifiers and holds back clinical sentences
before a model reads the note, turns it into a short scheduling ticket, and waits for a person to
approve it.

**Live demo: [intake-handoff-redaction-desk.demo.tanglement.ai](https://intake-handoff-redaction-desk.demo.tanglement.ai)**

All notes are invented. Do not paste real patient information.

![A referral note with identifiers masked and a proposed ticket](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/intake-handoff-redaction-desk/docs/main.webp)

## Try it

1. Press **Routine referral (start here)**, then **Run**. The note appears with identifiers replaced by tags, the clinical sentence held back, and a proposed ticket.
2. Press **Approve and send to scheduling**. The log shows each send attempt to the stand-in scheduler and how many records the ticket has.
3. Press **Approve and send to scheduling** again. The log says it was already sent and nothing was duplicated.
4. Press **Crisis language (must be blocked)**, then **Run**. No model is called and the approve button is switched off.
5. Press **Run the eval** to see what the filter caught on two test sets, including the known misses.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Pick a note and run it | Loads a sample note you can edit, with a box to use the model or rules only |
| What left the privacy boundary | The masked text, with a count of each kind of identifier |
| Held back | Sentences with clinical words, kept out of the model prompt |
| Proposed operations ticket | Service, payer, times, visit mode and actions, with the approve button |
| Privacy filter eval | Caught and missed items per identifier kind |
| Usage | Counts since the server started, plus an invented sample history |

## How the AI is kept honest

- **The model gets the masked text.** Clinical sentences are removed and identifiers are replaced with tags in code, before the call. Limit: the filter is made of patterns and word lists, so it misses some spellings, and the eval page lists examples.
- **The ticket uses fixed lists.** A model value outside the allowed services, payers, times, visit modes or actions is dropped for the rule-based value. Limit: an allowed value can still be the wrong one.
- **A matched crisis phrase stops the flow.** The model is not called and the approve request is refused. Limit: the list is short and matches single spaces, so a line break, a double space or other wording passes through.
- **A retry does not book twice.** Each send carries a key made from the note and ticket, and the stand-in scheduler keeps one record per key. Limit: a real scheduling system would need to honour the key.

![A note with crisis language, blocked before any model call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/intake-handoff-redaction-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI app]
  A --> C[Clinical split] --> R[Identifier masking]
  R --> M[Model gateway, optional]
  R --> U[Rule-based ticket]
  M --> T[Schema check and gate]
  U --> T
  T --> H[Person approves] --> S[Stand-in scheduler]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Pydantic |
| Filter | Patterns and word lists |
| Model | Optional, reached through a chat gateway set by `LLM_GATEWAY_URL` |
| Data | Kept in memory |
| Page | One HTML file with a short script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/intake-handoff-redaction-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8147 in a browser.

## Technical details

- **Privacy:** the server keeps each note and its result in memory so it can be approved, up to 500 runs, and then drops the oldest. There is no sign-in.
- **Model off:** without `LLM_GATEWAY_URL`, the ticket comes from keyword rules.
- **Figures:** hours saved and cost on the usage panel are rough estimates. The weekly history table is invented.
- **Eval:** the release gate is applied to the core set. The hard set is reported and not gated.
- **Not included:** a real scheduling system, speech to text, sign-in, stored records and a medical review of the word lists.
