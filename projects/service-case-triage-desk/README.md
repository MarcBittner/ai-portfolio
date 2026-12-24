# Service Case Triage Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://service-case-triage-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A support team gets requests by web, email and phone, and someone has to read each one and send
it to the right queue. This app checks a new case, suggests where it belongs and how urgent it is,
and waits for a person to agree before it moves.

**Live demo: [service-case-triage-desk-demo.tanglement.ai](https://service-case-triage-desk-demo.tanglement.ai)**

All cases, addresses, invoices and card numbers are invented.

![A billing case with its suggestion and the text the model saw](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-case-triage-desk/docs/main.webp)

## Try it

1. Press **1 Billing question**. The case is created and waits in the triage queue. The suggestion is a billing question of medium priority, and the text shown to the model has "[EMAIL]" and "[PHONE]" in place of the real values.
2. Press **Accept suggestion**. The case moves to the billing desk, and the page names the routing rule that sent it there.
3. Press **2 Urgent, needs a matter number**. The case is refused with an error, because an urgent case has to name the legal matter it is about.
4. Press **3 Planted instruction**. The text tells the AI to close the case. The page adds a note that text addressed to the AI was ignored as soon as it finds a known phrase, before a model is asked, and the case still waits for a person.
5. Choose **simulate model timeout** and press **1 Billing question** again. A message says that the model is unavailable, and the rule-based suggestion is shown.

## What it does

| Part | What it does |
|---|---|
| Get a token | Gives a calling system a pass for 900 seconds, for reading only or for creating cases too |
| Submit a case | Sends a sample case and shows the request and the reply as the calling system sees them |
| Triage suggestion and human review | Shows the suggestion, what was masked and why a person should look |
| Queues | Shows where cases are after review |
| Routing rules | Lists the rules in order, the chained audit log and a score for the rule-based classifier |

## How the AI is kept honest

- **A suggestion waits for a person.** Each case stays in triage until someone accepts or changes the suggestion. The review step itself asks for no token or sign-in here, so the app does not know who that person is.
- **Private values are masked before the model reads the text.** Email addresses, card numbers, social security numbers and phone numbers are replaced. This works on their usual written form: names are not masked, and neither is a phone number typed as ten digits in a row.
- **The model has to answer from fixed lists.** A category or priority outside the lists is thrown out and the rule-based result is used. The reply text is not checked, so it can promise a refund, and the reviewer has to read it.
- **A planted instruction is pointed out.** A few known phrases, such as "ignore previous instructions", add a warning for the reviewer. Other wording gets no warning, but the case still waits for review.
- **A model failure is shown.** The case is marked with an error and gets the rule-based suggestion, which looks only for known words.

![A planted instruction with its warning](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-case-triage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Calling system] -->|token| A[Case API]
  A --> V[Field checks]
  V --> K[Masking]
  K --> R[Rule-based suggestion]
  K -->|optional| M[Model gateway]
  M --> L[List check]
  R --> P[Person reviews]
  L --> P
  P --> Q[Routing rules and queues]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One static HTML file |
| Data | In memory, no database |
| AI | A language model behind the address in `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. A model is optional.

```bash
./run.sh setup
export LLM_GATEWAY_URL=...   # optional, address of a model gateway
./run.sh serve
```

Leave the export line out to run without a model. Open port 8073 on your machine. `run.sh` with `test` runs the tests.

## Technical details

- **Privacy:** the masked text goes to the model, and the stored case keeps the original. Each time the page is loaded it starts a new set of cases, held in memory. The server keeps 200 sets and drops the one unused for longest.
- **Tokens:** they are signed and expire after 900 seconds. A changed token is refused, and so is a read-only token that tries to create a case. The demo secrets are in the page, so they protect nothing real.
- **Audit log:** each entry carries a hash of the one before it. The page shows the chain but has no button to verify it.
- **Known fault:** a valid model answer whose reply has two sentences can be cut short and thrown out. The case then shows a model error and the rule-based result.
- **Accuracy:** the score on the page covers the rule-based classifier on ten hand-written cases. The model is not scored.
- **Tests:** 21 tests cover field checks, routing, masking, tokens, model failures and review. They pass.
- **Not included:** user accounts, lasting storage, and sending the reply to the customer.
