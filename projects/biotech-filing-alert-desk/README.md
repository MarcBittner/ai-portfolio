# Alerts from therapeutics company news, with the evidence marked

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An investor in drug companies has to read press releases, filings, regulator pages and call
transcripts. This app turns them into alerts with an event type and a severity. It names the
company when it can tell which one.

There is no live demo of this one. Run it on your own machine.

Every company, drug and number is invented.

![The alert table and a document with highlighted fields](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/biotech-filing-alert-desk/docs/main.webp)

## Try it

1. Press **Start live stream**. The 22 bundled items arrive in date order, and two of them fold into earlier ones.
2. In the table, click the alert about the Phase 3 ORCHID-2 trial. The viewer highlights each field and names the folded filing.
3. Click the alert that starts "Calder announced". Two companies share that name, so the company shows as abstained.
4. Press **Process it** to read the pasted sample about a missed trial goal. It is rated critical and is not stored.
5. Press **Run eval**, then **Call search_alerts (high and above)**.

## What it does

| Part | What it does |
|---|---|
| Live alert stream | Replays the bundled items into the alert table |
| Alerts | A table you can sort and filter by severity or ticker, with a weekly chart |
| Document viewer | Highlighted fields, the reasons for the company match, and **Write analyst note** |
| Paste your own item | Reads your text and shows the result, without saving it |
| Eval (labelled set, runs offline) | Scores the rules against hand-written answers |
| MCP: the same alerts for an AI client | Three tools: search, fetch one item, match a company |

## Why it is built this way

- **Rules decide the company, the fields, the event and the severity.** With a model gateway set, the model only writes a note and may suggest an event type, which is shown and not applied. The limit: the rules match keywords. "The clinical hold has not been lifted" is rated medium, the same as a lifted hold.
- **A shared company name is not guessed.** If the text has no other known name or ticker, the app abstains and lists the candidates. The limit: in "Zephyr Newco signed a license agreement with Orrin Cardio", the subject is Orrin Cardio.
- **A repeated story is folded into the first.** It needs the same company, dates a few days apart at most, and 60% overlap between the longer words. The limit: a report with a changed p-value can be folded into the older one.
- **A model note is checked for digits before it is shown.** A template replaces a note that fails. The limit: runs of digits are compared one by one, so "p=0.412" passes for an item with "n=412" and "p=0.003". Numbers written as words pass too.

![An abstained company with the reason shown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/biotech-filing-alert-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  I[Bundled or pasted items] --> R[Match company by date] --> X[Extract fields] --> C[Event and severity]
  C -->|bundled| F[Fold repeats] --> S[(In memory)]
  C -->|pasted, not stored| P[Browser page]
  S --> P
  S --> M[MCP endpoint]
  P -. write note .-> G[Model gateway, if set]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page with its own script |
| Model | A one-line template by default; a chat completions gateway if `LLM_GATEWAY_URL` is set |
| State | In memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/biotech-filing-alert-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m bioalert.evaluate
uvicorn bioalert.api:app --port 8060
```

Then open http://127.0.0.1:8060.

## Technical details

- **Privacy:** there is no sign-in. With a gateway set and the model box ticked, **Write analyst note** sends up to 900 characters of a bundled item, and a visitor address taken from the request, to the gateway. **Process it** does not call the gateway.
- **Aliases:** some company names carry start or end dates. After the acquisition date, the name Palisade Genetics points to the buyer. When a text has only a company's old name after a rename, it is matched and flagged `stale_alias`.
- **Fields:** phase, p-value, sample size, drug code, indication and trial outcome. Each is listed once at most. The indication codes are made up.
- **Outcome limit:** "has not yet met its primary endpoint" is read as met.
- **Data:** the bundled items are processed at start and held in memory.
- **Input limits:** pasted text is at most 4000 characters.
- **Evaluation:** it scores 22 hand-written items and six note checks. The set is small. It can catch some regressions and does not measure accuracy.
- **Not included:** real news feeds, speech to text, a real clinical vocabulary or a database.
