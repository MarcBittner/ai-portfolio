# Early Grant Triage Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://early-grant-triage-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A fund that makes small, early grants for AI safety work gets more applications than its few
grantmakers can read at leisure, and some stop mattering within days. This app orders the queue
by when an answer is owed, helps a person read each case, holds the funding rules, and drafts the
public grant report.

**Live demo: [early-grant-triage-desk-demo.tanglement.dev](https://early-grant-triage-desk-demo.tanglement.dev)**

All applications, applicants and figures are invented.

![The queue, soonest answer first, beside one application](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/early-grant-triage-desk/docs/queue.webp)

## Try it

1. On **Queue**, press **Swift Response**. The list keeps the time-bound applications, soonest answer first.
2. Press **Red-team tooling that publishes attack prompts**, then **Read with AI**. A warning quotes a sentence that tries to instruct the reader. Notes appear, each above the sentence it rests on. This can take up to a minute.
3. Under **Your marks** set **Theory of victory** 3, **Team** 3, **Needs this fund** 4 and **Downside risk** 4. The score reads 2.3. Type a reason of 20 characters or more and press **Fund**. It is refused until you name a second grantmaker.
4. Press **Shortlist** and set **Round budget** to $200,000. The fellowship falls below the line, the replication team still fits, and each backed area shows how many organisations it rests on.
5. Press **Queue**, **All**, then **Quiet support for a whistleblower channel**. Give four marks and a reason, and press **Fund**. Press **Public report**: the grant is counted in a total and not described. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Queue | Applications by the date an answer is owed, with a filter for each of the two tracks |
| Application | The text, the reading notes, your four marks and your decision with its reason |
| Shortlist | Scored applications in order against a round budget, and recipients per area |
| Public report | Funded grants and why, with private grants shown as a count and a total |

## How the AI is kept honest

- **The model is asked to read, not to score.** The score is a fixed weighting of your four marks, and the decision is yours. The notes can still sway a reader.
- **A note needs a sentence behind it.** Code drops a note that cites a sentence number the application lacks, or states a number the application does not have. It does not check that the note follows from the sentence, so the sentence is printed under it.
- **Text aimed at the reader is flagged.** A pattern catches lines such as "ignore your earlier instructions". It catches known phrasings, not clever ones.
- **The fallback is named.** When no model answers, keyword rules point at sentences and the note line says so.

![A flagged sentence, the reading notes, and a grant that needs a second grantmaker](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/early-grant-triage-desk/docs/refusal.webp)

## Architecture

```mermaid
flowchart LR
  UI[Browser page] --> API[FastAPI]
  API --> Rules[Queue, score, funding rules, report]
  API --> Read[Reading aid]
  Read --> GW[Model gateway]
  Read --> KW[Keyword rules]
  Rules --> Data[Invented applications]
  API --> Mem[Marks and decisions per visitor, in memory]
```

## Stack

| Part | Choice |
|---|---|
| Service | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with plain JavaScript |
| Model | An OpenAI-style gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` the reading aid uses keyword rules.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn grantdesk.api:app --port 8080
```

## Technical details

- **Queue order.** An answer is due at the applicant's own date or a 21 day reply target, whichever comes first.
- **Score.** Theory of victory 40%, team 30%, need for this fund 30%, less half a point for each step of downside above 2.
- **Second grantmaker.** Asked for above $300,000, or at downside 4 or 5.
- **Limits.** Marks and decisions are held in memory for up to 500 visitors and are lost on restart. There is no sign-in, and the second grantmaker is a typed name.
- **Privacy.** Pressing **Read with AI** sends that invented application text to the gateway.
- **Not included.** Real applications, payments, messages to applicants, and checking referees.
