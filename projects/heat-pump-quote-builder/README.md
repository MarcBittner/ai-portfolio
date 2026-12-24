# Heat pump quote builder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://heat-pump-quote-builder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A homeowner wants to know why a heat pump quote says what it says. This app turns notes from
a home visit into a quote with a reason on each line, and proposes a crew and install dates.

**Live demo: [heat-pump-quote-builder.demo.tanglement.ai](https://heat-pump-quote-builder.demo.tanglement.ai)**

The homes, prices, rebates and crews are invented.

![Facts read from the notes next to a priced quote](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/heat-pump-quote-builder/docs/main.webp)

## Try it

1. The note **1962 bungalow, small panel** is loaded. Press **Read notes**. The facts it finds are shown with the words they came from.
2. Press **Build quote**. Click the panel upgrade line to see its rule, arithmetic and source words.
3. Press **Approve quote and book**, then open **Install board** to see the dated steps.
4. Return to **Quote a home**, pick **Incomplete notes (should stop)** and press **Read notes**. The electrical panel is missing, so **Build quote** is disabled.
5. Open **Reader accuracy** to see where the offline reader misses.

## What it does

| Tab | What it does |
|---|---|
| Quote a home | Notes, facts you can correct, the priced quote and a proposed slot |
| Install board | Your booked jobs with their steps and dates |
| Reader accuracy | How the offline rules score on ten hand-labelled notes |

## How the AI is kept honest

- **The model reads notes and code sets prices.** Pricing is plain rules over the facts. The limit: a wrongly read fact can give a wrong price.
- **Made-up quotes from the model are caught.** Quoted words that are not in the notes are rejected, as is a whole number whose digits are not in its quote. The limit: a quote of punctuation, a decimal number or unrelated words can pass.
- **A missing area, panel size or ductwork stops the quote.** These have no default. The limit: the reader assumes values for other facts it does not find, and takes "ducts are not good" as good.
- **Booking prices the job again.** The server recomputes from the submitted facts and does not use a total from the browser. The limit: the facts themselves come from the browser.
- **The slot says why.** It names the wait that set the earliest possible start and notes each crew. The limit: crews and their busy days are made up.

![A note with a missing panel size stops the quote](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/heat-pump-quote-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> D[Django views]
  D --> E[Read and check facts]
  E -.optional.-> G[Model gateway]
  D --> P[Price rules]
  D --> S[Crew schedule]
  D --> Q[(Database)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, Django, gunicorn |
| Database | Django's `django.db.backends.sqlite3` |
| Page | React and TypeScript, bundled with esbuild |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Node.

```bash
cd projects/heat-pump-quote-builder
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd frontend && npm install
npx esbuild app.tsx --bundle --jsx=automatic --outfile=../src/heatquote/static/app.js
cd ..
python -m django migrate --settings=heatquote.settings
gunicorn heatquote.wsgi --bind=127.0.0.1:8080 --timeout 240
```

Open port 8080. The `Dockerfile` builds in two stages and also type-checks the page.

## Technical details

- **Model path:** rules answer first. Unless you have edited a fact or pressed **Build quote** meanwhile, the model's supported facts then replace theirs.
- **Privacy:** there is no sign-in. Bookings are listed by a random id kept per browser tab, which is not a security boundary. With a gateway set, **Read notes** sends the notes and that id to it.
- **Limits:** the note box takes 2,000 characters; past 2,000 booked quotes the oldest is deleted. The size estimate is per square foot, not a real load calculation.
- **Booking:** a database constraint stops one tab id booking a crew twice on a day. Each tab id has its own calendar.
- **Not included:** maps, utility data and payments.
