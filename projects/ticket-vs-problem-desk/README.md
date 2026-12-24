# Ticket vs Problem Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ticket-vs-problem-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A company asks for a chatbot to stop "where is my order?" calls. The people who take those
calls describe a bigger problem. This app puts both side by side, works out where the time
goes, says where AI does not help, and tests a small prototype before calling it ready.

**Live demo: [ticket-vs-problem-demo.tanglement.dev](https://ticket-vs-problem-demo.tanglement.dev)**

The company, the people and the numbers are invented.

![The chatbot request above a table of four problems and the hours each one costs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ticket-vs-problem-desk/docs/main.webp)

## Try it

1. Read the top of the page. Status calls cost 4.0 hours a week, 12% of the lost time. The largest problem costs 14.6 hours.
2. In the table, change the times a week for **“Where is my order?” calls** from 60 to 400. Under **2. Options, and where AI does not belong**, the "recommended" mark moves to **Text the customer when the truck leaves**. Change it back to 60.
3. In **Add a line from your own interview**, type "We shipped a filter that does not fit that model year and it came back" and press **Sort this note**. The page says which problem it was filed under, from which words, and whether a model or keyword rules did it.
4. In section 4, press **Start test session**, then **Check stock**, then **2 ship today, 4 arrive Thursday**. Your answer and time are recorded.
5. Press **Load 4 earlier sessions**. With your one right answer, the line starts with **Ready to ship**. Do another session with a wrong answer and it says **Not yet**.

## What it does

| Part | What it does |
|---|---|
| What the interviews cost | Four problems with counts and minutes you can change, ranked by hours a week |
| Interview notes | Six invented quotes, plus the notes of yours that match a problem |
| Options | Six ways to act, each marked **No AI**, **AI helps** or **AI is the product**, with build time and payback |
| The page for the executive | A memo that follows your numbers and the option you pick |
| Prototype | An order screen to test, with the bar for release set before testing |

## How the AI is kept honest

- **The model files notes and does not touch the numbers.** It names one of four problems for a note. Hours, ranking, payback and memo are sums in code. The limit: the share of time each option saves is a planning guess written in the code.
- **The model has to quote the note.** If the quoted words are not in the note, or the problem is not on the board, the answer is dropped and keyword rules sort the note. The limit: a real quote can still sit under the wrong problem.
- **The page says who sorted the note.** The result names the model or the keyword rules, and the reason when a model answer was refused. The limit: the model's name is whatever the model service reports.
- **It works without a model.** If none is set, if it fails, or after 20 model calls in a minute, keyword rules take over. The limit: a note without a known word, or with a tie between problems, gets no match.

![The recorded test sessions and the line that says whether the prototype may ship](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ticket-vs-problem-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> D[Discovery sums and release bar]
  P -->|POST /api/sort| H[Node HTTP server]
  H -->|note| M[Model gateway, optional]
  M --> Q[Quote and problem check]
  Q -->|passes| P
  Q -->|refused| K[Keyword rules]
  H -->|no model| K
  K --> P
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| Server | Node's own HTTP server, with no web framework |
| AI | A gateway that takes chat completion requests, set with `LLM_GATEWAY_URL`; the app runs without it |
| Tests | Vitest |

There is no database.

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run typecheck
npm run build   # builds the page and the server
npm start       # http://localhost:8080
```

## Technical details

- **Recommendation:** takes the problem with the most hours, then the option for it that pays back soonest. Payback counts two engineers at 40 hours a week.
- **Release bar:** five sessions, 80% right answers and a median time of 45 seconds or less.
- **Privacy:** your numbers, notes and sessions stay in the page, and a reload clears them. A note you sort is sent to the server. With a gateway set, it goes on to the model along with your network address. The server does not store it.
- **Limits:** a note can have 600 characters. The gateway gets 30 seconds to answer.
- **Tests:** nine tests cover the ranking, the recommendation, the memo, the release bar, the checks on model answers and the server.
- **Not included:** sign-in, saved data, real interviews, and prototypes for the other five options.
