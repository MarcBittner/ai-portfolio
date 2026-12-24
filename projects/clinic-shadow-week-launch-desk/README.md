# Clinic shadow week launch desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinic-shadow-week-launch-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a scheduling assistant answers a clinic's calls, it listens in for a week and works out what it would have booked.
This app is for the person who runs that launch. It compares the assistant with what the clinic's own staff booked. It turns
the differences into a few questions, says who must answer them, and shows which clinics can go live on the planned day.

**Live demo: [clinic-shadow-week-launch-desk-demo.tanglement.dev](https://clinic-shadow-week-launch-desk-demo.tanglement.dev)**

The health system, its clinics, providers, patients and payers are invented.

![Six clinics: two can go live on Monday, March 15, four are on hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-shadow-week-launch-desk/docs/screenshot.png)

## Try it

1. The first green button opens Harbor Pediatrics, which is on hold. Its rule sheet says Dr. Lin sees children up to 15 for a well child visit, but staff booked five who are 16 or 17. Press **Staff are right: change the sheet**. Harbor becomes Go, and the headline says 3 of 6.
2. Open Eastside Internal Medicine. Staff wrote "awv" nine times and the assistant does not know the word. Press **Add to the word list**. Calls left to staff fall from 10 to 1. The question about Dr. Okafor still holds the clinic back.
3. Open Riverside Women's Health. Type `bleeding` as the phrase and `KA` as the initials, then press **Add the phrase**. It works, but it also stops three ordinary calls. Press **Undo** and add the suggested phrase instead.
4. Open Westhill Cardiology and press **Write the message**. The clinic had only 20 calls, so the message asks for 3 more working days and names Monday, March 22.

## What it does

| Part | What it does |
|---|---|
| Go or hold, clinic by clinic | Shows the decision, the earliest day and what is missing |
| The open clinic | Lists its questions, who can answer, and which ones can wait |
| Tell the clinic | Writes the message with the questions and the due day |
| The calls | Shows what staff booked next to what the assistant could book |
| Dates, limits and your own week | Changes the plan, or replays a week you paste |

## How the AI is kept honest

- **The clinic's rule sheet decides, not a model.** The assistant's bookings are worked out from the sheet, the word list and the nurse line phrases. When no rule fits, the call goes to staff.
- **One missed nurse line call holds a clinic.** The limit is zero and has no setting. It covers only calls that staff themselves sent to the nurse. A new phrase needs typed initials, which the app cannot verify.
- **An answer is tested before it counts.** Each answer replays the whole week, and the screen lists the clinics whose numbers change. It is the week that raised the question, so new calls may go worse.
- **A model may write the message, and code checks it.** Code looks for the provider or word of each question, the dates, new numbers and a few promise words. If one is wrong you get the fixed template and the reason. It does not check the meaning, so read the message before you send it.
- **A good week is not proof.** With 40 booked calls and no wrong provider, the true share could still be about 7%. The screen gives that upper bound for each clinic.

![Riverside Women's Health: the question for the clinical lead and what each phrase would stop](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-shadow-week-launch-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  S[Rule sheet, word list, nurse phrases] --> R[Replay]
  C[Shadow week calls] --> R
  R --> D[Differences grouped into questions]
  D --> L[Limits and working day calendar]
  L --> U[React page]
  U -->|answers| R
  L --> T[Message template]
  T --> M[Language model, optional]
  M --> K[Check on questions, dates, numbers]
  K --> U
  T --> U
```

## Stack

| Layer | Choice |
|---|---|
| Replay, questions and dates | Python 3.11, FastAPI |
| Page | TypeScript, React 19, Vite |
| Model | A chat completions endpoint, called with httpx |
| Tests | pytest and Vitest |

## Run it

Needs Docker.

```sh
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/clinic-shadow-week-launch-desk
docker build -t clinic-shadow-week-launch-desk .
docker run --rm -p 8080:8080 clinic-shadow-week-launch-desk
```

Open http://localhost:8080. To use a model, pass `LLM_GATEWAY_URL` with an OpenAI-compatible address, and `LLM_MODEL` and `LLM_API_KEY` if it needs them.

## Technical details

- **Your data:** answers to the sample stay in the browser. A week you paste goes to the server for the replay and is not stored. Paste only invented or de-identified data.
- **Size:** up to 2,000 calls, 100 open questions and 3 MB a request.
- **Which questions are needed:** it takes the smallest set among a clinic's six biggest questions that clears the limits, then adds the others one by one.
- **Dates:** working days skip weekends and the holidays you enter. One day is kept to replay the answers and one to freeze changes before go-live. The days allowed for an answer are fixed planning values, not measured.
- **Tests:** a small week worked out by hand, the calendar, the upper bound, bad files, bad replies and a dead model address.
- **Not included:** listening to calls, reading free speech, and a connection to a scheduling system.
