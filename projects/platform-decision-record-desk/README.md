# Platform Decision Record Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-decision-record-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![HTML](https://img.shields.io/badge/HTML-E34F26?logo=html5&logoColor=white)](https://developer.mozilla.org/en-US/docs/Web/HTML)

Large engineering teams argue about where a new capability should live, and later nobody remembers why it was
decided. This app ranks the options by what matters to the business, checks each one against the shared platform
standards, and turns the choice into a reviewed written record.

**Live demo: [platform-decision-record-desk.demo.tanglement.ai](https://platform-decision-record-desk.demo.tanglement.ai)**

The two sample questions are about health plan diagnostics. The teams, scores and data are invented.

![The ranked options, with the standards each one breaks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-decision-record-desk/docs/main.webp)

## Try it

1. Open the page. The question is **Where do genetic-test prior-authorization rules run?** and each weight is 3. **Keep rules in the policy monolith** is first, and no single weight change alters that.
2. Move the sliders for **Testability** and **Reversibility** to 5. The margin shrinks from 10 to 2.7 points, and the desk names two weights that would now change the winner.
3. Set them back to 3. As **Chosen option** pick **New rules service, event driven** and press **Propose decision record**. It is refused until you say why the third-ranked option wins, and why it may skip contract tests.
4. Under **Review and accept**, press **Approve** as two different reviewers, one with the role **architect**. The status becomes "accepted".
5. Read the result under **The decision record**: options, weights, exceptions, tests and rollout steps.

## What it does

| Part | What it does |
|---|---|
| Design question | Offers two scenarios, one with four options and one with three |
| Say what matters | Six criteria, each with a weight from 0 to 5 |
| Options, ranked | Shows the score, the margin and the standards an option departs from |
| Propose the decision | Asks for the reasons the choice needs before it is recorded |
| Review and accept | Collects approvals and change requests |
| The decision record | Writes the outcome as Markdown |

## Why it is built this way

- **The desk says what would change the answer.** It tries weights at 0 and at 5, skipping a set that is all zeros, and names the first change of winner it finds for each. Limit: it moves one weight at a time, and the scores of the options are typed by hand in `data.go`.
- **Standards are data, and they are checked for each option.** For the chosen option, a departure from a warning standard needs a written reason. A departure from a blocking one, such as the shared login, makes the record "rejected" even with approvals. Limit: the desk checks that a reason is there, not that it is good. A single letter passes.
- **Acceptance follows fixed rules.** It takes two approvals, one from an architect, and no open change request. The author's name is refused as a reviewer. Limit: names and roles are typed in, so a trailing space or a second name gets past this.
- **The record lists tests and rollout for the chosen option.** An option that uses SQS gets a test for repeated messages, and one without audit logging is told to add it. Limit: these are written templates and are not linked to real tests.

![An accepted decision record with its exception and review log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-decision-record-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| A[Go server]
  A --> S[Scoring and what-if]
  A --> P[Proposal and review rules]
  D[Scenarios, criteria and standards in code] --> S
  S --> P
  P --> M[Decisions in memory]
  M --> R[Markdown record]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, `net/http` from the standard library |
| Page | One HTML file with plain script, embedded in the binary |
| Data | In memory. Scenarios and standards are in `internal/advisor/data.go` |
| Tests | Go `testing`, plus a Playwright walk of the page in `tests/walk.py` |

## Run it

Needs Go 1.22 or later. There are no keys and no database.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/platform-decision-record-desk
go test ./...
PORT=8080 go run ./cmd/server   # then open http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in. Records are in memory, a restart clears them, and the API lists them to whoever asks, so do not type anything private.
- **Score:** each option has a value from 1 to 5 per criterion. The score is the weighted sum as a share of the highest possible sum, out of 100.
- **Reviews:** the latest review from each name counts. A later change request reopens an accepted record.
- **API:** `GET /api/catalog`, `POST /api/analyse`, `GET /api/decisions`, `POST /api/decisions`, `POST /api/decisions/{id}/reviews`, `GET /api/decisions/{id}/adr.md` and `GET /health`.
- **Tests:** ranking, weight changes, blocking standards, proposal and review rules, the Markdown record, and the API from start to end.
- **Not included:** your own scenarios or standards, which need a code change, and storage on disk.
