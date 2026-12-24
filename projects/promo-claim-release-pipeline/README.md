# Promotional Claim Release Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://promo-claim-release-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that market medicines may only say what has been approved, and every piece needs medical,
legal and regulatory sign-off before it goes out. This app drafts a piece from approved claims,
holds it until three reviewers sign, sends it to the business systems, and pulls it back when a
claim is withdrawn.

**Live demo: [promo-claim-release-pipeline-demo.tanglement.dev](https://promo-claim-release-pipeline-demo.tanglement.dev)**

The medicine, studies, claims and people are invented.

![A writer's draft with its blocking findings listed under each line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/promo-claim-release-pipeline/docs/review.png)

## Try it

1. On **Review desk**, read the piece **P-001**. An agency writer's draft has red findings for a banned word, changed figures, an expired claim and a fact with no claim behind it. **Approve as medical** is refused while they stand.
2. Press **Week 16 results for prescribers**, then **Draft the piece**. The new piece lists the claims retrieved for the brief and who wrote it: a model, or the rule-built writer if no model answered.
3. Press **Approve as medical**, **Approve as legal** and **Approve as regulatory**. Tick **drop the email platform's reply** and press **Release to 3 systems**. One delivery times out. Press **Send again**: each system answers "already there" and holds one copy.
4. Open **Claims and recall**. Press **Forged signature** on C-01: nothing changes. Then press **Withdraw**: the released piece is recalled from all three systems, shown under **Connected systems**.
5. Open **Rule tests** and press **Run the test set**. It also shows the lines the rules miss.

**Reset** starts over.

## Screens

| Screen | What it does |
|---|---|
| Review desk | Brief, draft, findings per line, editing, sign-offs, release and delivery results |
| Claims and recall | The claims library, and the vault events that withdraw a claim |
| Connected systems | What each system holds, under its own field names, and the field mapping |
| Rule tests | Labelled good and bad lines run through the checks, counted per kind |
| Audit log | Who did what, each entry chained to the one before by hash |

## How the AI is kept honest

- **The model picks claims; code copies their wording.** It returns claim ids, a subject and an opening line. Ids outside the retrieved list are dropped. The limit: it can still pick a poor mix of claims, which is for reviewers to judge.
- **Its own two sentences are checked like a writer's.** A subject or opening that fails is swapped for neutral wording and the page says so. The limit: the checks match words, so an implied benefit can pass.
- **Edited lines are compared with the claim they cite.** Figures and their order, required qualifiers, audience, expiry and added words are checked. The limit: a subtle change of meaning in reused words can slip through.
- **A sign-off belongs to one version.** An edit clears sign-offs, and signing an older version is refused. The limit: the three reviewer roles are buttons here, with no login.
- **Personal data is removed from the brief before drafting.** Email addresses, phone numbers, birth dates and record numbers are matched by pattern. The limit: names are not detected.

![Delivery results after a lost reply and a resend, with one idempotency key per system](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/promo-claim-release-pipeline/docs/release.png)

## Architecture

```mermaid
flowchart LR
  B[Brief] --> S[Remove personal data] --> R[Retrieve approved claims]
  R --> M[Model plans, or rule writer] --> A[Copy claim wording]
  A --> C[Checks] --> H[Medical, legal, regulatory] --> D[Deliver with idempotency key]
  D --> V[Content vault]
  D --> E[Marketing platform]
  D --> L[Document library]
  V -- signed claim.withdrawn webhook --> X[Recall and clear sign-offs]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic |
| Interface | One HTML page with plain JavaScript |
| Retrieval | TF-IDF cosine similarity, written in the project |
| AI | A shared gateway to free language models, with a rule-built writer as the fallback |
| Integrations | Signed webhooks (HMAC SHA-256) and idempotency keys |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn promo_release.api:app --port 8080
```

Set `LLM_GATEWAY_URL=off` to run without a model.

## Technical details

- **Connected systems:** the vault, marketing platform and document library are stand-ins inside the app, shaped after Veeva PromoMats, Salesforce Marketing Cloud and SharePoint. No vendor API is called, and their field names here are illustrative.
- **Webhook:** `POST /hooks/vault` takes `claim.withdrawn` events with an `x-signature` header. The signing secret is created at start and not published, so the page sends events through a simulate route that signs them and uses the same receiver. A repeated event id is ignored.
- **State:** each visitor gets a separate in-memory workspace behind a session cookie, up to 200. A restart clears them.
- **Limits:** each workspace holds 20 pieces and makes 8 model drafts. The model may be a small one, and the page names which answered.
- **Retrieval:** eight claims do not need embeddings or a vector database. A larger library would.
- **Not included:** login and identity federation, file exchange, a database, and warehouse pipelines.
