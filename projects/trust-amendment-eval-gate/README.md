# Trust amendment eval gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://trust-amendment-eval-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A family trust is often changed, and software can report a term that no longer applies. This demo is for the engineer who must improve that reading without breaking what already works. It runs a new version against a suite of verified answers, blocks one that gets something newly wrong, and lets a person's correction become a new case.

**Live demo: [trust-amendment-eval-gate-demo.tanglement.dev](https://trust-amendment-eval-gate-demo.tanglement.dev)**

All families, people and documents are invented.

![The shipped version reads the wrong payout age, and candidate A is blocked for breaking one case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trust-amendment-eval-gate/docs/screenshot.png)

## Try it

1. Press **Reset sample data**, then **Run suite on candidate A**. It scores 10 of 11 against 7 for the shipped version, and is still **blocked**: one successor trustee that was right is now wrong. The screen shows the paragraph behind it.
2. Press **Run suite on candidate B**. It **can ship**: 10 of 11 right, 1 sent to a person, 0 newly wrong.
3. Press **Ship candidate B**. The age at the top changes from 35 to 30. Follow **Go to the review queue**.
4. Under **Adeyemi Family Trust**, type `Celia Brandt` in **Value**, choose the §7.1 paragraph of **Second Amendment (unsigned draft)** in **Supporting paragraph** and press **Save as verified case**. It is refused because that draft was not signed.
5. Type `Jonah Abara`, choose the §7.1 paragraph of **First Amendment** and press **Save as verified case**. The suite grows to 12 cases. Press **Run suite on candidate A** again: it now breaks two of them.

![After the five steps: candidate A now breaks two cases, one of them the case a person added](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trust-amendment-eval-gate/docs/detail.png)

## What it does

| Control | What happens |
|---|---|
| Run suite on candidate A or B | Scores the candidate and the shipped version on the same cases, side by side |
| Ship candidate A or B | Ships a run made on the present suite, if it gets no case newly wrong |
| Review queue | Shows a suggestion, the paragraph in doubt, and a form for the right value |
| Save as verified case | Checks the value against the chosen paragraph, then adds it to the suite |

## Why it is built this way

- **Code applies the amendments in date order.** A reader turns a paragraph into an operation: set, remove, revoke or restate. Which document wins is then a rule with tests, not something a model is asked to remember. Limit: the rules read the sentence shapes in the sample data, and names of two words.
- **The gate compares case by case.** A candidate that raises the total but breaks one case does not ship. Limit: sending a case to a person does not block, so the count of those is shown beside the result.
- **An unreadable paragraph on a tracked section goes to a person.** Candidate B keeps the old value and marks it as possibly out of date. Limit: the sample paragraphs come tagged with their section number. An unread paragraph with no tag, such as a revocation in unfamiliar words, is not flagged.
- **A correction has to stand on a document still in force.** The chosen paragraph must give the value. Limit: the rules decide what is in force. They do not judge whether later wording replaced the paragraph, and the page cannot change a case already in the suite.

## Architecture

```mermaid
flowchart LR
  D[Invented trust documents] --> R[Reader: rules, or a model checked by code]
  R --> A[Apply operations in date order]
  A --> G[Gate: candidate against shipped]
  S[(PostgreSQL: cases, runs, shipped)] --> G
  G --> Q[Review queue]
  Q --> S
```

With `LLM_GATEWAY_URL` set to an OpenAI-compatible endpoint (`LLM_GATEWAY_KEY` is optional), candidates A and B ask the model to read the amendments, one call for each household, in parallel. A reading is dropped unless its quote is in the paragraph and code finds support for it there. If a call fails, or a paragraph gets no accepted reading, the rules read it. The screen says which read it. A model can change the results in the steps above. The check cannot tell which of two names in a paragraph is the right one; the eval cases are there for that.

## Stack

| Part | Choice |
|---|---|
| Server | Go 1.22, standard library HTTP |
| Store | PostgreSQL 15 through `pgx` |
| Page | Plain HTML, CSS and JavaScript, built into the binary |
| Package | Docker |

## Run it

```bash
cd projects/trust-amendment-eval-gate
docker build -t trust-amendment-eval-gate .
docker run -p 8080:8080 trust-amendment-eval-gate
```

Open port 8080. The container starts its own database, or uses `DATABASE_URL` when set.

## Technical details

- `docs.go` holds the invented documents and starting cases, `read.go` the rule reader, `resolve.go` the three versions, `model.go` the model reader and its checks, `eval.go` the gate and the correction rule, `store.go` what is kept.
- Tests cover the amendment rules, the gate, review flags, refused corrections, two corrections sent at once, model failure, invented model readings, and the steps above over HTTP. Tests that need a database are skipped when `DATABASE_URL` is not set.
- Visitors share the data; a restart resets it.
- Not included: reading scanned or PDF documents, finding section numbers in a document, sign-in.
