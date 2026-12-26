# Outreach by open visits

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://outreach-by-open-visits-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A heating and plumbing company has seven open visits and 118 customers who are due. Text them all and
too many say yes. Text too few and a technician waits. This app works out how many texts fit the open
visits, says why each homeowner was picked, and books the ones who answer.

**Live demo: [outreach-by-open-visits-demo.tanglement.dev](https://outreach-by-open-visits-demo.tanglement.dev)**

The company, its customers and their replies are invented. No text message is sent.

![Seven open visits, the chance of too many yes, and the 16 homeowners to text now](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/outreach-by-open-visits/docs/screenshot.png)

## Try it

1. Press **Text everyone instead**, then **Let the replies come in**. 6 homeowners said yes, and there is no visit for them.
2. Press **Reset sample data**, then **Send these texts** and **Let the replies come in**. 4 are booked, and one who smells gas goes to a person at once.
3. Send the next two rounds the same way. The week is full after 33 texts, and nobody was turned away.
4. Press **Tech is out** beside Quinn Hale. The agent may not give away the visit kept for emergencies. Press **Use a visit kept for emergencies**, then **Let the replies come in**. Quinn Hale has a new time.
5. Under "Write a reply yourself", type "stop by Wednesday after lunch" and press **Let the agent read it**. It is not taken for a STOP. The week is full by now, so the answer is the waiting list.

## Screens

| Screen | What it does |
|---|---|
| This week | The open visits, the size of the next round, the replies with what the agent did, the reason for each homeowner, and the rules |
| Customers and visits | The three tables as CSV. Edit them, paste your own or open a file |

## How the AI is kept honest

- **The open visits set the number of texts.** The app works out the chance that more homeowners say yes than there are visits, and stops before it passes the limit. With few past texts the guess is wide, so fewer go out. The limit: 10% counts for one round and one trade. In 2,000 simulated weeks of three rounds, 18% had more yes than visits.
- **Danger, money and STOP are never left to the model.** Fixed rules read each reply first. Gas, smoke, a flood, a price or a complaint goes to a person, who keeps the talk until the office presses **Office has called**. The limit: the rules know a list of English words, and a danger told in other words depends on the model.
- **A visit is booked when the homeowner names an open time, takes an offered one or says that any time works.** The model must quote the words that name the time. If the quote is not in the message, or rules and model read different days, the agent asks again. The same goes for "not in the morning". The limit: a quote proves the words were there, not that the model understood them.
- **Without a model it still works.** The rules read alone, unclear messages go to a person, and the page says which of the two was at work.

![Replies from homeowners, what the agent answered, and the one that needs a call now](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/outreach-by-open-visits/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[CSV tables, rules and log] --> B[board.py: state of the week]
  B --> C[chance.py: size of the round]
  C --> P[React page]
  P -->|reply| R[reading.py: rules and checks]
  R -. optional .-> M[Model gateway]
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| Data | CSV tables and a log, sent by the page. No database |
| Page | TypeScript, React 19, Vite |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/outreach-by-open-visits/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn openvisits.main:app --port 8080
```

Open http://localhost:8080.

## Technical details

- **The chance:** a beta-binomial for each reason to call, added up over the reasons. Before the first text, each share of yes is taken as equally likely.
- **Learning:** the answers of this week join the past ones. Silence counts as no once the replies are in. A late yes still counts and is still read.
- **State:** the page keeps a log of steps, and the server works the week out from it each time. Your data stays in the browser tab. The server stores nothing.
- **Sample replies:** they were picked so that texting all gives about as many yes as the past answers predict.
- **Model:** it gets an id and the message, no name. `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT` are optional. At most 60 calls an hour, and none for a minute after one that failed.
- **Limits:** 3,000 customers and 200 visits. A visit fits by trade and time only, not by skill, address or drive time.
- **Not included:** sending real texts, quiet hours, phone calls, sign-in, links to a booking system.
