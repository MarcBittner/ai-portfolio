# Loyalty Ledger Engine Advisor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://loyalty-ledger-engine-advisor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Points programs go wrong quietly: an order credited twice, points that should have expired, a
tier that no longer matches. This app replays the full history, finds those faults, proposes
the correction and waits for a person to approve it.

**Live demo: [loyalty-ledger-engine-advisor.demo.tanglement.ai](https://loyalty-ledger-engine-advisor.demo.tanglement.ai)**

The members and their history are invented.

![The analysis page listing the findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loyalty-ledger-engine-advisor/docs/main.webp)

## Try it

All visitors share one ledger, so press **reset it to the start** at the bottom first.

1. Press **Analyze the ledger**. Five findings appear.
2. Open **The same order was credited twice**. The change is one reverse entry of -800 and a balance going from 1900 to 1100. Press **Apply (simulated)**: refused, with no approval on record.
3. Press **Ask the model to explain**, then read the source line under the answer.
4. Press **Approve**, then **Apply (simulated)**. The finding shows as applied in the list.
5. Open **Stored tiers are out of date**. It touches 12 members and is blocked. Press **Split into smaller change sets**, then approve and apply each one.

## Screens

| Screen | What it does |
|---|---|
| Overview | What the ledger holds and where to start |
| Analysis | The findings with members, points and status; open one for its change and buttons |
| Storage | Estimates the size of three key-value layouts, and can ask a model to pick |
| Eval | Scores the findings against a hand-written answer key |
| Audit | Lists approvals, splits, applies, and refusals for missing approval or size |

## How the AI is kept honest

- **Code finds the faults; the model only explains them.** A replay of the log computes balances, expiry, duplicate orders, stray reversals and tiers. Limit: it checks for the five fault types listed on the Eval screen and no others.
- **A model answer with new digits is thrown away.** Commas are removed, and each unbroken run of the digits 0 to 9 must be in the computed facts, or the rule text is shown. Limit: a right number used wrongly, a decimal built from known parts, a number in words or other digit characters, or a wrong statement passes.
- **Applying needs an approval on record.** The server refuses an apply without one, whatever the page shows. Limit: there is no sign-in, so any visitor can approve.
- **Big changes are blocked.** A change that touches more than 10 members or moves more than 5,000 points cannot be approved or applied. Limit: the tier finding can be split into sets of at most 10 that pass.
- **A fix is a new entry, and history is not rewritten.** Fixes are appended as reverse, expire or void entries. Limit: balance and tier fixes change only the stored copy, and add no entry.

![A finding with its proposed change and blast radius](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loyalty-ledger-engine-advisor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> H[Go HTTP server]
  H --> A[Advisor: findings, approval, limits]
  A --> R[Replay engine]
  R --> S[(Checksummed log file, read through mmap on Linux)]
  A --> P[(Stored balances and tiers, in memory)]
  H -->|facts to explain| G[Model gateway, optional]
  G --> N[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only, HTML templates |
| Page | one stylesheet and one small script |
| Data | an append-only log file in a temporary folder, checksummed per entry |
| Model | gateway answering `/v1/chat/completions` without a key; rule text without one |
| Tests | Go tests and an eval command |

## Run it

Needs Go 1.22 or later.

```bash
cd projects/loyalty-ledger-engine-advisor
go test ./...
go run ./cmd/ledgerd eval     # scores the findings; a non-zero exit is a failure
go run ./cmd/ledgerd          # port 8080 unless PORT is set
```

Set `LLM_GATEWAY_URL` to get model explanations.

## Technical details

- **Rules:** points expire 365 days after they are earned. A burn takes from the lot that expires first. Tiers come from the last 365 days of earning: silver from 1,000, gold from 5,000, platinum from 15,000.
- **Data:** 140 generated members from a fixed random seed plus nine hand-built ones. Four of the nine have a fault; five look like faults and are not.
- **Eval:** it compares each finding's class, entry kinds, points total and blocked flag with the answer key, and tests the approval and size gates. It does not check each entry's amount. The data and the key are written in this project, so it catches regressions and says nothing about real ledgers.
- **Model calls:** the computed facts, a fixed instruction and a visitor id taken from the forwarded-for header or network address go to the gateway. A busy gateway, an error or its offline tier gives the rule text.
- **Storage figures:** arithmetic for 5,000,000 members, 48 events a year, over five years, using constants in the code and this ledger's average entry size. No storage engine is measured.
- **Limits:** one ledger per server, rebuilt on restart. Applying changes this demo's ledger only.
- **Not included:** user accounts, roles, a database, or a connection to a real loyalty system.
