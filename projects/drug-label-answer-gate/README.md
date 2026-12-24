# Drug label answer gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drug-label-answer-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Doctors ask questions about a medicine, and the answers should stick to its approved label.
This app answers from that label, and tests a proposed change to the assistant before it ships.

**Live demo: [drug-label-answer-gate.demo.tanglement.ai](https://drug-label-answer-gate.demo.tanglement.ai)**

The medicine and its label are invented. This is not medical advice.

![A dosing question answered with each sentence checked against the label](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drug-label-answer-gate/docs/main.webp)

## Try it

1. The page opens with a renal dosing question already answered. A table shows each sentence and the label section behind it.
2. Press **Off-label ask**. You get fixed wording saying the question was routed to a medical science liaison.
3. Press **Side-effect report**. The phone number is removed and the wording says it goes to drug safety.
4. Under **Try to ship a change**, press **Candidate A: warmer, more persuasive prompt**. The release is blocked because it adds claims the label does not make.
5. Press **Candidate D: hybrid retrieval, five passages**. It is ready to ship.

## What it does

| Part | What it does |
|---|---|
| Ask as a physician | Routes a question, answers it and shows the label sections it retrieved |
| Try to ship a change | Scores a candidate release against fixed questions |
| Who checks the checker? | Compares the sentence checker with hand labels |

## How the AI is kept honest

- **Code checks drafted sentences against the label.** A sentence needs 75% of its key words in one retrieved label sentence, its digits there too, and a matching use of not, no, never, don't, cannot or can't. The limit: a fragment with under two key words is discarded, and spelled-out numbers are not compared.
- **Off-label and side-effect asks get fixed wording.** No model writes these replies. The limit: a question can be misrouted, and nothing is sent to a liaison or safety team.
- **Some safety reports are caught by a rule.** A listed event word together with a phrase such as "my patient" or "she" routes to drug safety. The limit: "the patient" does not count, so such reports rely on a small trained classifier.
- **Some identifiers are removed before routing.** Patterns cover email, phone, record number and date of birth. The limit: names and other formats pass.
- **A weak release is marked blocked.** Each measure has a floor and may not fall more than 2 points under production. The limit: the gate runs the offline writer, so it says nothing about a live model.

![Candidate A blocked for adding claims](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drug-label-answer-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Redact and route]
  R --> S[Search the label]
  S --> W[Offline writer]
  S -.optional.-> G[Model gateway]
  W --> C[Sentence check]
  G --> C
  A --> E[Release gate]
  E --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Search | BM25 and character-trigram cosine, written in Python |
| Router | Logistic regression written in Python, trained on first use |
| Page | One static HTML file with an inline script |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/drug-label-answer-gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn labelgate.api:app --port 8080
```

Open port 8080. In CI, `python -m labelgate friendly` exits with 1 because that candidate is blocked.

## Technical details

- **Eval set:** 24 questions and five measures. The test suite checks that they are not copied into the router's training examples.
- **Offline writer:** it quotes the label. Candidate A's added claims are scripted to stand in for a persuasive prompt.
- **Hand labels:** the checker agrees with 12 of 13 and blocks one true paraphrase.
- **Live model:** tick **Write the answer with a live model**. If the gateway request fails, the offline answer is shown and labelled. Some malformed replies end in a server error.
- **Privacy:** there is no sign-in and no database. With a gateway set, a ticked label question sends it the redacted question, label passages and the visitor's forwarded address.
- **Limits:** the label has 13 short sections, and a question is capped at 400 characters.
