# Booked Meeting Acceptance Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://booked-meeting-acceptance-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)

A sales development rep books meetings for an account executive. Some are turned down because
the buyer never named a problem, does not decide, or is tied to another supplier. This page
reads the call behind each booked meeting, says whether it will hold, and gives the question to
ask before it is too late.

**Live demo: [booked-meeting-acceptance-check-demo.tanglement.dev](https://booked-meeting-acceptance-check-demo.tanglement.dev)**

All companies, people and calls are invented.

![Seven booked meetings with a verdict each, and the question to ask on the call-back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booked-meeting-acceptance-check/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The line at the top reads: 7 booked, but 2 would be accepted.
2. **Bexley Catering Supply** is open and marked **Call back first**. The rep said "ten hours a week" and the buyer only said "Yeah, I guess so." That is marked **Weak**.
3. Under **Try an answer**, press the first answer, then **Save answer and check again**. The meeting turns to **Ready for the AE** and the count goes to 3. Press **Undo last change** and try the second answer: the meeting is now one to **Cancel**.
4. Open **Tallow & Pine Furniture**. The buyer was friendly, but is under contract until 30 September 2027. The page says when to call again: 30 June 2027.
5. Press **Check my own call** and paste a call of your own, or press **Change what AEs accept** and set **Fewest employees** to 30. **Quill Street Paper** is no longer cancelled.

## What it does

| Part | What it does |
|---|---|
| Booked meetings | The week in order, each with a verdict and the reason |
| Ask on the call-back | The missing question. Your answer is added to the call and the call is checked again |
| What the buyer told you | Six checks, with the buyer's sentence and its line |
| The call | The transcript with the lines that counted marked |
| Note for the account executive | A handover note to copy, with quotes |
| What your AEs accept | Company size, industries, regions, required answers and lead times |

## How the AI is kept honest

- **The rep's words are not evidence.** Quotes come from the buyer's lines. If the rep names the problem and the buyer just agrees, it counts as weak. A clear yes does count for facts such as who decides.
- **AI can add a finding, not remove one.** **Read again with AI** asks a language model for sentences the rules missed. What the rules found stays. An added finding can still change the verdict.
- **Code checks each AI finding.** The quote must be in that line, the buyer must have said it, and code reads the date or number from it. Findings that fail are listed with the reason. A quote can still be real and be misread.
- **It works without a model.** When no model is connected or its answer is unusable, the page says "Read by rules" and the verdict stands.

![The same meeting after the call-back, ready to hand over](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booked-meeting-acceptance-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, week kept in the browser] -->|calls and rule| F[FastAPI]
  F --> R[Rules read the buyer's lines]
  R --> V[Verdict and next question]
  F -->|Read again with AI| M[Language model]
  M --> C[Check against the call] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, httpx |
| Page | TypeScript, React 19, Vite |
| Storage | `localStorage` in the visitor's browser |
| Tests | pytest and Vitest |

## Run it

Needs Docker.

```bash
docker build -t booked-meeting-acceptance-check .
docker run -p 8080:8080 booked-meeting-acceptance-check
```

Then open `http://localhost:8080`. For the AI reading, pass `LLM_GATEWAY_URL` with the address of an OpenAI-compatible server. `LLM_MODEL` and `LLM_API_KEY` are optional.

## Technical details

- **Privacy:** the server keeps no calls. With a model connected, **Read again with AI** sends that one transcript to it, so use invented calls on a public address.
- **Dates:** "until the end of September" or "in three months" is worked out from the day of the call.
- **Order of verdicts:** a request not to be contacted comes first, then a wrong company or no problem, then a contract or a far date, then missing answers.
- **Limits:** the rules know common English phrases, not every way to say a thing. A required answer they do not recognise shows as missing, so the page asks again. A contract or a refusal they do not recognise is not noticed: the check **Nothing in the way** then says **Not heard**, which is not a yes. They can also misread a sentence, which is why the quote is shown.
- **Input:** up to 20,000 characters and 400 turns a call. Lines start with the speaker, for example `Rep:` and `Buyer:`. With names, the page asks who the rep is.
- **Tests:** dates, phrases and verdicts were worked out by hand first. The model tests use a local server that gives wrong answers on purpose.
- **Not included:** sound recordings, a CRM connection (there is a CSV file instead), calendar time zones and sign-in.
