# Safety sprint review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://safety-sprint-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A program that runs research sprints ends each round with many projects to review. Each author
should get useful feedback and a fair rating, but some reviewers score harder than others. This
app corrects for that, drafts feedback and shows whether a change to the program helped.

**Live demo: [safety-sprint-review-desk.demo.tanglement.ai](https://safety-sprint-review-desk.demo.tanglement.ai)**

All people, projects and numbers are invented.

![The end-of-sprint review with ratings adjusted for reviewer strictness](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/safety-sprint-review-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Raw average**. The cards count 11 strong yes. Press **Adjusted for strictness** and they count 14.
2. Press **Missed at intake**, then the row for Participant 051. You see both reviewers' scores, how strict each is, and the feedback to send.
3. Under **Add your review**, choose 1 for all four scores and press **Add review**. The rating drops to Yes and the feedback starts with a hold line because reviewers disagree.
4. Press **Did the change help?**. The score for explaining why it matters went up. The share of strong yes is too close to call.
5. Press **Open problems**. Under the sandbagging problem, fill in **First experiment** and press **Save problem**. It changes to ready for newcomers.

## Screens

| Screen | What it does |
|---|---|
| End-of-sprint review | 112 sample submissions with ratings, filters, detail, feedback and your review |
| Reviewer strictness | How far each reviewer scores above or below average, and how many reviews they gave |
| Did the change help? | Round 6 against round 7, with a likely range for each change |
| Open problems | What each research problem still needs before a newcomer can start |

## Why it is built this way

- **Strictness is fitted from shared work.** Six projects in each round are scored by all five reviewers and the rest by two. A plain average rewards whoever drew a generous reviewer.
- **A wide gap holds the feedback.** When adjusted scores differ by 1.25 points or more, the draft starts with a hold line. It is a warning in the text and does not stop you copying it.
- **Feedback comes from fixed rules.** It is built from scores and reviewer notes, so no model writes praise. Your note is copied in as typed.
- **A comparison can say it does not know.** A change whose 95 percent range includes zero is called too close to call. A before and after view does not show what caused a change.

![A held review after adding a much lower score](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/safety-sprint-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Sample rounds in memory]
  A --> S[Strictness fit and ratings]
  A --> F[Feedback text]
  A --> C[Round comparison]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML file |
| Data | Two sample rounds built from a fixed seed |
| Model | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn sprintreview.app:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Ratings:** an adjusted score of 4.0 or more is strong yes, 3.2 or more is yes, otherwise not yet.
- **Your review:** it counts as given, without a strictness correction, and replaces your earlier one on that project.
- **Sharing:** data is shared by all visitors and reset on restart or with the reset button.
- **Not included:** sign-in, a database, sending messages and a language model.
