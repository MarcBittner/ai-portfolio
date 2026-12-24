# Launch Compliance Review Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://launch-compliance-review-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![potion-base-8M](https://img.shields.io/badge/potion--base--8M-6E56CF)

A legal and compliance team has to clear new products before they launch. For each one it must
find the policy that applies, spot what is missing, chase the owners and sign off with a record.
This desk lists what blocks each launch, shows the policy section behind it, and answers questions
from the policy files.

**Live demo: [launch-compliance-review-desk-demo.tanglement.dev](https://launch-compliance-review-desk-demo.tanglement.dev)**

The firm, products, policies and people are invented.

![Launch requirements, each with its policy section, finding and action item](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-compliance-review-desk/docs/main.webp)

## Try it

1. On **Launch requirements**, the card **Stablecoin rewards account** reads **blocked**. Press **Sign off launch**. The desk refuses: 5 open actions and 6 unreviewed findings.
2. In row **R2**, open **Read the section** to see the policy text. Type a fix of at least 10 characters in **What was done**, press **Close action**, then **Accept**. The card drops to 4 open actions and 5 to review.
3. Open **Ask the policy files** and press **Which amount triggers information collection for transfers to a self-hosted wallet?** The answer quotes AML 3.2, then follows its reference to AML 3.1 for the amount.
4. Press **What is the capital requirement for a licensed custodian?** The policy files do not cover it, so the page says **Not answered**.
5. Open **Benchmark** and press **Run benchmark**. Three search setups are scored on the same 28 questions, and the ones the last setup still gets wrong are listed.

## Screens

| Screen | What it does |
|---|---|
| Launch requirements | Three launches, each requirement with its policy section, finding, owner, due date and reviewer decision |
| Ask the policy files | Quotes an answer, or declines, and shows the search steps that led there |
| Benchmark | Scores three search setups by kind of question and lists the remaining failures |
| Audit trail | Who accepted, overrode, closed or signed what, and whether the hash chain is intact |

## How the AI is kept honest

- **Answers are quoted, not written.** The main answer is made of whole sentences copied from the policy files, each with its section number. If the best section matches too little of the question, the desk declines. It can still quote the wrong section, and the benchmark lists where it does.
- **A model draft is checked sentence by sentence.** A sentence is marked rejected if it cites no retrieved section, states a figure that section lacks, or shares too few words with it. The check compares words and digits, not meaning: a sentence with an added "not", or a number spelled out, can pass.
- **Code decides the findings and a person decides on them.** A written rule compares each launch fact with a limit. A reviewer accepts the result or overrides it with a reason. The reviewer name is free text, so it is a record and not proof of identity.
- **Sign-off is blocked while work is open.** The server refuses it until every finding is reviewed and every action closed. This is checked at the moment of signing: a finding overridden afterwards does not withdraw the signature.

![An answer quoted from two linked policy sections, with the search steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-compliance-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  P[Policy files] --> I[Keyword and vector index]
  I --> R[Search, rewrite, follow references]
  A --> R --> Q[Quoted answer or decline]
  L[Launch facts and rules] --> D[Findings, actions, sign-off] --> H[Hash-chained audit trail]
  R --> D
  A --> D
  Q -->|draft on request| M[Language model] --> C[Sentence check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | Plain JavaScript, HTML and CSS with no build step |
| Search | BM25 keyword scores and `potion-base-8M` embeddings through model2vec and NumPy |
| Data | JSON files and text policy files, with state in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The first start downloads the embedding model. Run from this folder.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn --factory launchdesk.api:create_app --port 8080
```

Then open http://localhost:8080. The **Draft in plain words with a language model** button also needs `LLM_GATEWAY_URL`, an address that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Search:** each policy section is one chunk. Keyword and vector ranks are fused, then reordered by a formula over question coverage, similarity and title words. If the evidence is weak, the question is retried with policy terms from a fixed word list. References are followed one step.
- **Benchmark limits:** the word list contains terms from the benchmark's own questions, such as `sure-fire` and `embargoed`. The score says little about new questions.
- **Privacy:** there is no sign-in, and visitors share one set of data. **Reset sample data** clears it for everyone. A draft request sends the question, the policy text and the visitor's network address to the model endpoint.
- **Data:** kept in memory and lost on restart. Confirmed answers come back when the same question is asked again.
- **Tests:** search, references, declining, sign-off rules, audit chain and draft check.
- **Not included:** sign-in, a database, and reading of PDF or image files.
