# AI Request Decision Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-request-decision-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)

Many departments want AI and one small team has to build it. This page works out who gets the
team's hours, who gets a no and why, and which running pilot should end. It counts the time people
spend checking what the AI wrote, which is where many promised savings go.

**Live demo: [ai-request-decision-desk-demo.tanglement.dev](https://ai-request-decision-desk-demo.tanglement.dev)**

The company, a pharmacy benefit manager, its requests, its pilots and the member in the sample mail are invented.

![The call for this cycle, the list of requests and the pilot that should stop](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-request-decision-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**, then **1. See why a pilot that looks fast should stop**. Drafting an RFP answer is 34.7 minutes faster, and checking and corrections take 33.8 of them. Tick **Keep it one more cycle anyway**: the meeting notes roll-out has to wait. Untick it.
2. Press **2. Fix the data problem in prior authorization**. Member data would go into the general assistant, so it is blocked. Set **Tool** to **Approved platform**. It moves to **Start** and pushes the formulary letters to **Later**.
3. Press **Send to the committees**. Under "Deciding as", pick **AI enablement team** and press **Approve**: it is refused. Pick each committee and approve, then press **Start the pilot**.
4. Press **3. Read a mail with member data in it**, then **Read the mail**. The name, member number and birth date are gone, and each fact shows the words it came from. Press **Add it to the list** and fill in what is open.

## What it does

| Part | What it does |
|---|---|
| The call for this cycle | Fits the best set of work into the team's hours, and compares it with serving whoever asks most often |
| Request | The sum per item, the rules checked, facts to edit, and an answer to send to the department |
| Running pilot | Times before and with AI, a verdict, and a box for your own log |
| Add a request from a mail | Masks member details, reads the facts, turns gaps into questions |
| Committees | Approve or return, and a paper to download with the figures of each request |
| Decision record | What was approved, declined or retired, with the reason |

## How the AI is kept honest

- **Member details are masked before a model reads the mail.** Patterns in `reading.py` replace names, member numbers, birth dates, phone numbers and e-mail addresses. Limit: a name is found only if it stands at least once next to a word such as "member" or "'s appeal". Look for others yourself.
- **A fact has to quote the mail.** Code checks that the quote is there and holds the number and the unit. Otherwise the fact is dropped, and the page says which. Limit: a real quote can still be misunderstood, so the words are shown beside each fact.
- **The stricter reading wins.** If fixed rules see member data and the model says there is none, the rules count. Limit: this covers data, tool, leaving the company and deciding alone.
- **No model decides.** The yes, the no and the stop come from written rules in `rules.py`. Limit: they are as good as the minutes people enter.

![A request approved by both committees after its data problem was fixed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-request-decision-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: requests, pilots, record] --> A[FastAPI]
  A --> R[rules.py: verdicts and best set] --> B
  A --> S[steps.py: committees, start, close] --> R
  A --> M[reading.py: mask] -->|optional| L[Language model] --> C[check each quote] --> B
  M --> F[fixed rules] --> C
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Screen | JavaScript, HTML and CSS, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11.

```bash
cd projects/ai-request-decision-desk
pip install -e ".[dev]"
pytest -q
uvicorn decisiondesk.main:app --port 8080   # then open http://localhost:8080
```

## Technical details

- **Verdict on a request:** protected data and unchecked outside work come first, then "a written rule is enough", then the hours left after checking, corrections and upkeep. The build has to be earned back in 6 months.
- **Verdict on a pilot:** at least 20 timed items on each side and a 90% range for the saving. It stops when the top of the range is under what it has to save, and rolls out when the bottom reaches it and no larger share of errors got out.
- **Best set:** an exact search for the set that saves most over 12 months less its build hours. The sponsor's department counts one and a half times.
- **Approvals** hold for the facts they were given for. Change a fact and they are void. There is no sign-in, so the role is picked by hand.
- **Privacy:** the browser keeps the work and sends it with each request. The server stores nothing, so a restart loses nothing.
- **Model:** set `LLM_GATEWAY_URL` to an address that speaks the OpenAI chat format, with `LLM_API_KEY` and `LLM_MODEL` if it needs them. Without it, or when it fails, fixed rules read the mail and the page says so.
- **Not included:** sign-in, links to mail or ticket systems, and training records.
