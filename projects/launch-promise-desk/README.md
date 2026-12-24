# Launch Promise Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://launch-promise-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232a?logo=react)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small regional team launches AI agents for customers in several countries and languages. Launch dates
get promised in sales calls, before anyone checks whether the language works, where the data may live, or who is free.
This desk says which date you can promise each customer, what decides it, and what to change this week.

**Live demo: [launch-promise-desk-demo.tanglement.dev](https://launch-promise-desk-demo.tanglement.dev)**

All customers, people and figures are invented.

![Six customers, the date each can be promised, and what to change this week](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-promise-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The team can keep 1 of 6 dates, and **$348,000** is at risk. **What decides the date** gives the reason for each customer.
2. Press **Log an escalation**, then **Put it on the plan**. A live customer now takes the speech engineer for 7 days. Four dates move and the risk rises to **$540,000**.
3. Read **What to change this week**. Booking a partner speech engineer did not pay before the escalation. Now it is in the best set. Press **Take these changes**: the risk falls to **$253,500**.
4. Click **Blue Dome Insurance**, choose **Russian** and press **Write the reply**. The letter confirms the date, moves voice to a second release and names no other customer.
5. Open **New customer from notes**, press **Use the English sample**, then **Read the notes**. Each requirement shows the words it came from. Press **Add to the plan** to see what one more customer does.

## Screens

| Screen | What it does |
|---|---|
| Promises | Date, answer and reason for each customer, the changes worth making, the reply, and who is booked when |
| New customer from notes | Turns call notes in English or Russian into requirements you can correct |
| Asks to Product | What each missing part is worth to the region, and the last useful delivery date |
| Team and readiness | People, leave, partners, test results, data rules, and loading your own board |

## How the AI is kept honest

- **The model never sets a date.** Dates come from a planner that books each step on a real person's free days. The model only reads notes and words letters.
- **Every quote is looked up.** A requirement counts only if its quote is in the notes and states that value. The rest is listed under **Left out by the checks**.
- **A letter is checked before you see it.** Code refuses a draft with a wrong or extra date, a sum, a guarantee, or another customer's name.
- **It works without a model.** Keyword rules read the notes and a standard letter goes out instead. The screen says which one you are reading.
- **A language has to prove itself.** 184 of 200 test calls passed is 92%, but it could be as low as 88.3%. That does not clear a 90% bar, so the desk plans more test calls.

![Where the days until one go-live go](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-promise-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    UI[React screens] --> P[Planner]
    UI --> W[Web worker: tries changes and orders] --> P
    UI --> L[(Local storage: your board)]
  end
  UI -->|notes, letter facts| A[FastAPI]
  A --> R[Rules and checks]
  A -->|optional| M[OpenAI-compatible model]
  M --> R
```

## Stack

| Layer | Choice |
|---|---|
| Planner and screens | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI |
| AI | Any OpenAI-compatible address in `LLM_GATEWAY_URL` |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```bash
docker build -t launch-promise-desk .
docker run --rm -p 8080:8080 launch-promise-desk
```

Then open http://localhost:8080. To use a model, add `-e LLM_GATEWAY_URL=...`, and if it needs them `LLM_MODEL` and `LLM_API_KEY`.

## Technical details

- **Planning rule:** customers are served in order. A step takes the first free days of the person who finishes it soonest, and pauses for work booked earlier. Escalations come first. A shared part, such as a language, is built once.
- **Promise date:** the date if all work runs over by the margin you set. Money at risk uses this date too.
- **Advice:** up to three changes at once, each with the best order of customers. The order search skips only branches that cannot win, and a test compares it with trying every order.
- **Money:** a late signed launch pays its weekly penalty, for at most 12 weeks. An open deal is lost once it is later than the customer accepts.
- **Privacy:** the board stays in your browser, so visitors do not see each other's changes. The server stores nothing. Notes go to the model only when one is connected.
- **Limits:** 8 customers, 60 weeks, 8,000 characters of notes, 20 model calls a minute. Public holidays are not known. The data rules per country are sample settings, not legal advice.
- **Not included:** sign-in, a shared team board, sending letters, links to a CRM or calendar.
