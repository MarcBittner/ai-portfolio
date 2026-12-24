# Training Request Cause Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://training-request-cause-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A manager asks the learning team for a course. AI can now draft it in days, but a course cannot fix a bad tool or a heavy workload. This desk checks each request against real results before anyone designs anything, and says: build it, build something smaller, fix something else, or go and find out.

**Live demo: [training-request-cause-desk-demo.tanglement.dev](https://training-request-cause-desk-demo.tanglement.dev)**

All requests, people and figures are invented.

![Six requests for training, with the decision and the design hours for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/training-request-cause-desk/docs/screenshot.png)

## Try it

1. Press **Start with:** *Refunds over the limit*. The sponsor sees 80.5% for people who took the course and 67.2% for the rest. Like for like it is 74.2% and 73.9%. The new refund screen closes the gap, not the course.
2. Press **Write the answer** for a reply to the sponsor.
3. Press **← All requests** and open *Discovery calls that miss the need*. It is *Not ready*, because nobody has watched the task being done. Press **Fill in the sample sheet**, then **Add these results**. It becomes *Build smaller*: a 60 hour practice session, not a 280 hour course.
4. Press **← All requests**. It waits, because safety work took 320 of the 360 hours. Set **Design hours you have** to 380 and it fits.
5. Open *Supplier risk forms sent back*. The course and a guide went to the same people, so neither gets the credit. Press **Load the one-month trial results**. The guide did it.

## What it does

| Screen | What it does |
|---|---|
| All requests | Hours asked against hours backed, the decision for each request, and what fits your capacity |
| One request | The sponsor's comparison beside the fair one, each possible cause with its likely range, interview quotes, next steps and the answer to the sponsor |
| Add a request | Takes your own results table and interview notes |

## How the AI is kept honest

- **Quotes do not approve a course.** They open a question. A cause counts when the results per person show it. A quote can hold a course back, when it names a cause nobody measured.
- **Like is compared with like.** People are compared only with others who match on the other measured conditions. If two changes went to the same people, the desk says so and plans a trial. What the table leaves out stays unseen.
- **Model quotes are checked against the notes.** A quote that is not there word for word is refused, and so is a request for training. Refusals are listed with the reason. Whether it fits the cause is your call: press **Drop** if not.
- **The answer is checked before you see it.** A model may word the reply, but the decision must appear word for word and its numbers must be in the facts. A draft that fails is replaced by the template. Tone is not checked.
- **The screen says who wrote it.** Without a model, or when it fails, keyword rules read the notes and a template writes the reply. The rules miss unusual wording.

![One request: the sponsor's comparison, the fair one, and what would close the gap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/training-request-cause-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, work kept in the browser tab] -->|requests and settings| A[FastAPI]
  A --> T[Table checks] --> E[Like-for-like comparison and decision]
  E --> B
  A --> N[Keyword rules for notes]
  A --> W[Reply template]
  N -->|if LLM_GATEWAY_URL is set| M[Language model]
  W -->|if LLM_GATEWAY_URL is set| M
  M --> C[Quote, number and decision checks] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic. The statistics are plain Python |
| Front end | TypeScript, React 18, Vite |
| AI | Optional: a gateway that answers `/v1/chat/completions` and picks the model itself |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t training-request-cause-desk .
docker run -p 8080:8080 training-request-cause-desk
```

Open `http://localhost:8080`. To connect a model, set `LLM_GATEWAY_URL` with `-e`. The app sends no key and no model name.

## Technical details

- **Privacy:** the server stores nothing. Work lives in the browser tab. With a model connected, interview notes and the facts of a reply go to that gateway, with a hash of the visitor's network address.
- **The comparison:** people are the unit, not single tries. Results carry a 95% range. Each side needs six people.
- **The rule:** a cause is shown when its range is above zero and it closes at least 10% of the gap. It is ruled out when even the good end closes under 25%. A full course needs at least half of the people watched to fail, and a last course that was not ruled out. See the constants in `engine.py`.
- **The money:** shown with its sum. It assumes the table covers one month.
- **Your data:** up to 20 requests, 2,000 people each, pasted as CSV or tab separated text.
- **Limits:** it shows a likely cause, not proof. Points from several causes are added, which can overstate the total.
- **Tests:** hand-worked cases, bad tables, false quotes, invented numbers, broken gateways, the guided path.
- **Not included:** sign-in, a shared team queue, links to a learning platform.
