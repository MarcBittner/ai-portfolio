# Benefits intake and lawyer matching

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://benefits-intake-attorney-match.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone refused disability benefits writes what happened. This app reads it with fixed text
patterns, decides the next step, suggests a lawyer and drafts a kind reply for a reviewer to approve.

**Live demo: [benefits-intake-attorney-match.demo.tanglement.ai](https://benefits-intake-attorney-match.demo.tanglement.ai)**

All people, firms and rules are invented. It is not legal advice.

![The four checks and ranked lawyers for a denied claim](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefits-intake-attorney-match/docs/main.webp)

## Try it

1. Click the first example, **Denied, appeal clock running**. You see four checks, most with a quoted sentence, an appeal date and ranked firms.
2. Tick **make the model say something wrong** and press **Run intake**. A scripted bad reply is blocked and standard wording is shown.
3. Click **Someone who needs a call now**. No message is drafted, and the button reads **I called them**.
4. Open **Team dashboard** to see the first 30 waiting cases, call cases at the top, and recent log entries.
5. Open **Matching release gate** and press **Check v2 · chases win rate**, which is blocked. **Check v3 · in-house team backs up appeals** passes.

Cases and the live ranking version are shared by all visitors.

## Screens

| Screen | What it shows |
|---|---|
| Intake | The story, four checks, the verdict, firms, the draft and your decision |
| Team dashboard | Counts, the waiting queue and who did what |
| Matching release gate | A candidate ranking replayed against v1, and **Ship it** |
| Eval | 22 labelled stories, scored beside a keyword baseline, with the one miss |

## How the AI is kept honest

- **Code decides, the model words the message.** Verdict, date and ranking are plain functions. They read text by pattern, so unfamiliar phrasing can be missed.
- **Crisis patterns come first.** A match outranks the other results and no draft is written. The list is short: "I want to die" is not matched.
- **A model draft is checked.** It is blocked for certain promise phrases, leaving out a suggested firm, or digits not found in the facts. "You'll win this" passes, and so do numbers in words.
- **A different firm needs a reason.** It must be at least 8 characters. The message is then redrafted and marked sent without being shown to you first.
- **A ranking change is replayed first.** It runs 60 cases against listed capacity, starting empty, and must pass four checks to ship.

Approval does not recheck open slots for the suggested firm. Several cases screened early can be sent to a firm with fewer slots.

![A model reply blocked for a promise and invented numbers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefits-intake-attorney-match/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Four checks] --> V[Verdict]
  V --> M[Firm ranking]
  M --> D[Draft] --> G[Model gateway]
  D --> C[Draft checks]
  C --> H[Reviewer]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| API | FastAPI with Pydantic, served by Uvicorn |
| Page | One static HTML file with its own script |
| AI | Optional, over a chat completions gateway |
| Data | Invented firms and stories in the code, state in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m intakematch.evaluate
uvicorn intakematch.api:app --port 8080
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and no model name. Without it, the draft is standard wording.

## Technical details

- **Checks:** safety, medical evidence, work and earnings, and deadline, run in a thread pool.
- **Demo rules:** the earnings limit is $1,600. Work history needs 5 years, and an age can be mistaken for it.
- **Dates:** counted from a fixed demo day, 10 December 2026. The appeal date is 65 days after the letter, moved off weekends.
- **Date format:** write it like "denial letter dated October 20, 2026", with the full month name.
- **Closed window:** a missed appeal date is shown but does not change the verdict.
- **State:** the last 200 cases and 500 log entries, in memory. A restart clears them.
- **Privacy:** there is no login. A draft request sends the drafted facts, not the whole story, to the gateway. The facts can include a pay figure. The first draft also sends your network address.
- **Tests:** cover the checks, the draft rules, the ranking gate and the API, with no model call.
- **Not included:** no real firms, no document upload and no message delivery.
