# ML Talent Sourcing Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ml-talent-sourcing-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A sourcer filling data science and research roles misses strong people whose headline just
says "Applied Scientist". This app also searches what they have built, shows where the
qualified people are, scores a first-message test and prepares a brief for the recruiter.

**Live demo: [ml-talent-sourcing-desk.demo.tanglement.ai](https://ml-talent-sourcing-desk.demo.tanglement.ai)**

All people, roles and numbers are invented.

![Search results for an open role](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ml-talent-sourcing-desk/docs/main.webp)

## Try it

1. On **1. Search**, read the line under the search box and the four source counts. Add "NOT transformer" to the end of **Boolean search** and press **Run search** to see the GitHub and paper counts drop.
2. Open **2. Market map**. It shows which segments hold the qualified people and how many there are if you drop a requirement.
3. Back on **1. Search**, press **Open** beside the first candidate. On the Outreach tab, press **Draft message**. The line underneath says whether a model or the template wrote it.
4. Under **Message test**, press **Score the test**. Change **Replies** for message B to 9 and score again: it now says to keep testing and about how many sends are needed.
5. Open **4. Handoff and funnel**. Read what supports each requirement. Press **Hand off to recruiter**, then read the next-hour advice under the funnel.

## Screens

| Screen | What it does |
|---|---|
| Search | Boolean search over four invented sources, with search strings to paste into a web search |
| Market map | Qualified people by segment, and what dropping a requirement changes |
| Outreach | Drafts a first message and scores a test of two messages |
| Handoff and funnel | The brief with what supports the requirements met, and stage rates against plan |

## How the AI is kept honest

A model does one job: drafting the first message. Search and scoring are plain code.

- **The search is parsed, not guessed.** It reads AND, OR, NOT, quotes, brackets and a minus before a word, and a word counts where no plain letter a to z or digit touches it. A search ending in AND, or with an unclosed bracket, gives an error. The limit: operators must be capitals, so a lowercase "or" is searched as a word, and some odd strings are accepted.
- **Qualified means each requirement has public text behind it.** The handoff button stays disabled until then, and gaps become questions for the first call. The limit: a headline alone can meet a requirement, and a matching word does not test the skill.
- **Code checks the model's message.** The draft must contain the title of the person's work and the role, stay within 110 words and avoid a "$", "£" or "€" just before a digit, "salary" and "guarantee". The limit: these are text patterns, so "200k dollars" or "200€" passes.
- **A failed draft gives the template.** So does an unset endpoint or one that refuses the connection, and a person with no public work gets a generic one. The limit: a malformed address, a cut-off reply or one in an unexpected shape can make the request fail instead.
- **A reply rate comes with a 95% range.** The test names a winner when p is below 0.05. The limit: it does not correct for scoring the same test again and again.

![The outreach tab with a drafted message](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ml-talent-sourcing-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[core.py: search, map, funnel, test]
  C --> Q[boolean.py: parser]
  C --> D[data.py: seeded people and roles]
  A --> D
  A --> I[ai.py: draft and checks]
  I -.optional.-> M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, uvicorn |
| Page | HTML, CSS and plain JavaScript |
| Model | Optional endpoint at `LLM_GATEWAY_URL` |
| Data | Seeded in memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder. Without `LLM_GATEWAY_URL` the message comes from the template.

```bash
pip install -e ".[dev]"
pytest
uvicorn sourcedesk.app:app --port 8080
```

Then open http://localhost:8080. The API description is at `/docs`.

## Technical details

- **Data:** 240 invented people, the same on each start.
- **Model request:** the first name, the work title, the role and the team, with fixed instructions. It sends no API key and no model name. A header carries the visitor's forwarded address, empty when there is none.
- **Statistics:** a two-proportion z-test with Wilson ranges. The number of sends needed assumes 80% power.
- **Tests:** the parser, search, market map, funnel, message test, handoff rule and the draft checks for title, role and pay.
- **Not included:** searching outside sites, an applicant tracking system, sign-in, sending messages.
