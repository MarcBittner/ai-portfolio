# Free sample requests from creators

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://creator-sample-approval-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Brands that sell through creators get many requests for free samples, and each yes costs a
product and a commission promise. This app applies a brand's written rules to one creator's
numbers and answers approve, decline or review. A language model may suggest the answer, and
code checks it.

**Live demo: [creator-sample-approval-gate-demo.tanglement.dev](https://creator-sample-approval-gate-demo.tanglement.dev)**

The brand, the creators and their numbers are invented.

![A creator's numbers with the checked decision and next steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-sample-approval-gate/docs/main.webp)

## Try it

1. With **A strong fit** selected, press **Run it**. No rule fires: approve, with 18% commission.
2. Press **Send decision to the creator (simulated)**. The line says approved and that nothing external changed, and the audit table gets a row.
3. Choose **Big following, never posts** and press **Run it**. Rule R2 declines: 90,000 followers, but 1 post from 6 samples.
4. Under Bad proposals press **Approve a big account that never posts**. It is rejected, with the rule that should have fired.
5. Choose **Private profile** and press **Run it**. No change is proposed, and it says what to ask the creator for.

## What it does

It is one page.

| Part | What it does |
|---|---|
| Cases | Six requests with the brand policy; five show the creator's numbers and one profile is private |
| Result | The proposal, the checks, the next steps and the approve or reject buttons. The private profile gets a short explanation instead |
| Bad proposals | Five hand-written wrong answers to try against the checks |
| Audit | The last 50 decisions since the server started |
| Eval | Scores five cases and the wrong answers with the checks, and confirms that the private one gets no proposal |

The rules: R1 declines a creator with fewer than 5,000 followers and under $500 in 30-day
sales. R2 declines one who has had 3 or more samples and posted about fewer than 40% of them.
R3 declines a creator outside activewear. R4 asks for review when the budget left is less than
one sample, and R5 when engagement is under 0.5%. A decline beats a review. Approved creators
get 15% commission under $1,000 in sales, 18% up to $5,000 and 20% above.

## How the AI is kept honest

- **Code recomputes the call.** The rule list, the decision and the commission tier must each match what code works out. The limit: the reason is checked only for being non-empty text of up to 300 characters, so it can say anything.
- **A rejected suggestion is replaced by the code's answer.** A plain text reply, or a wrong rule list, decision or commission, is set aside and labelled. The limit: some unusual replies, in shape or characters, make the request fail instead.
- **A budget problem goes to a person.** A low budget alone gives review, so the creator is not told no. The limit: when a decline rule also fires, decline wins.
- **Sending is simulated.** Approving adds a line to a list in memory. The limit: there is no sign-in and visitors share that list; after about 200 runs on one server, run numbers repeat and an approval can be recorded against another case.

![A wrong proposal rejected by the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-sample-approval-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> E[Run engine]
  E --> R[Rules in code]
  E -->|Ask the model first| M[Model gateway]
  M --> E
  E --> R
  A --> L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| Model | An optional gateway with a chat completions API, called with `urllib` |
| Tests | pytest, plus an offline eval |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. No model is required. From a clone of the repository:

```bash
cd projects/creator-sample-approval-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Then open port 8080 on your own machine.

## Technical details

- **Model:** set `LLM_GATEWAY_URL` so that **Ask the model first** reaches a model; without it, the code's answer is shown. The request carries the case text and a visitor address. The private profile is not sent.
- **Eval:** 11 checks, made of six cases and five wrong answers. It exits with 1 if one fails.
- **Private profile:** the abstention is listed for that case in code; missing data is not detected in general.
- **Tests:** they cover rules R2 to R4, the wrong answers, the model path with a local stand-in, and the approve flow.
- **Not included:** reading real creator accounts, sending messages, shipping samples and storing history.
