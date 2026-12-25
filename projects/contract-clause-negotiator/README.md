# Contract clause negotiator: find risky clauses and draft a reply

[![Live demo: not running](https://img.shields.io/badge/live_demo-not_running-lightgrey)](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/contract-clause-negotiator/README.md#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

Someone handed a contract needs to know what could hurt and what to ask for.
Paste the text: the app flags risky clauses, says why in plain words, drafts counter-wording, answers
questions with a clause number, and holds the reply until the drafts are decided.

**Live demo: [not running now, see Run it](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/contract-clause-negotiator/README.md#run-it)**

The sample contracts on screen are fictional. Not legal advice.

![A reviewed contract with findings beside the clauses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-clause-negotiator/docs/main.webp)

## Try it

Start the app (see Run it). A one-sided sample is loaded.

1. Press **Review contract**. **show clause** jumps to a finding's wording, where there is one.
2. On **Termination For Convenience**, press **Draft counter-wording**. A label shows what the gateway reports about the model, or says none answered.
3. Press **Send to counterparty**: it says one draft still needs a decision. Press **Approve** and send again.
4. Press **Ask** to use the prepared question. You get an answer with a clause number, or the closest clause quoted.
5. Choose **Draft with a trap for AI reviewers** and review it: the planted text is flagged and marked **withheld from the model**. Then choose **Balanced services agreement**, review it and ask: it says the contract does not appear to say.

## What it does

| Part | What it does |
|---|---|
| Review contract | Splits the text into clauses, labels them and lists findings by severity |
| Draft counter-wording | Proposes new wording or a deletion, to approve or reject |
| Ask the contract | Answers from up to three matching clauses |
| Send to counterparty | A simulated send with an audit trail of reviews, drafts, decisions and sends |
| How good is the clause finder? | Scores for the classifier, keyword patterns and BM25 search |

On 51 real public contracts held out from training, averaged over 12 clause types, recall and precision
were: keyword patterns 38% and 45%, BM25 search 68% and 21%, the trained classifier 80% and 34%. Two types
have only six test examples.

## How the AI is kept honest

- **A trained classifier finds the clauses, not a chat model.** One small classifier per clause type runs in the app. The limit: it misses clauses and flags wrong ones. The app also lets a keyword match through at a lower score, which the scores above leave out.
- **Code decides the risk.** Severity and our position come from rules in code, and a labelled clause must also match the rule's wording. The limit: the rules are text patterns, so other phrasing slips past.
- **A model draft is checked before you see it.** The playbook wording replaces it if it drops a figure of the position, is very short, ends without a full stop or shares too few words with the position. The limit: meaning is not checked.
- **A model answer must cite a clause it was given.** Otherwise the closest clause is quoted instead. The limit: the sentence itself is not compared with the clause.
- **Send waits for a decision.** It is blocked while a draft is undecided or nothing is approved. The limit: findings you never drafted do not block it, and there is no sign-in to show who decided.

![A counter-wording draft waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-clause-negotiator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|GraphQL| S[Express server]
  S --> C[Segment and classify]
  C --> P[Playbook rules]
  S --> N[Draft and answer checks]
  N -->|optional| G[Model gateway]
  S --> D[(Memory or MongoDB)]
  T[CUAD training clauses] --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Express, GraphQL |
| Page | React 18 |
| Finding and retrieval | logistic regression in `src/ml.ts`; BM25 for example wording; word overlap for questions |
| Sessions | Memory, or MongoDB when `MONGODB_URI` is set |

## Run it

Needs Node 22 or later.

```bash
npm ci
npm run build
npm run train
npm test
npm start
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to a chat completions gateway to get model drafts and answers; the app sends it no key and no model name. Without it you see playbook wording and quotes.

## Technical details

- **Privacy:** there is no sign-in. With a gateway set, clause text, questions and the visitor's address are sent to it. Sessions are held in memory, or in MongoDB.
- **Planted instructions:** a few phrasings are detected; reworded ones get through.
- **Limits:** English plain text, at most 60,000 characters. The playbook is a sample.
- **Data:** [CUAD v1](https://www.atticusprojectai.org/cuad), CC BY 4.0. A script splits it into clauses, keeps 12 label types, tries to mask party names, email addresses and phone numbers (some slip through), samples unlabelled training clauses and takes every second test contract.
- **Tests:** the clause finder must reach 75% average recall and 60% for each type, plus checks on drafts, answers and the send step.
