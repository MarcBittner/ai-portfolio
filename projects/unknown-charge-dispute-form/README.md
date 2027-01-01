# A member's message about an unknown charge, turned into a dispute form

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://unknown-charge-dispute-form.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude Sonnet, recorded answers](https://img.shields.io/badge/Claude-Sonnet_(recorded)-D97757)

A credit union member writes that a charge on the account is not theirs, and leaves out a fact. The card team
must start work anyway. This app fills in the dispute form (the claim that a charge is wrong), asks for
what is missing, sets the due date, and says when a person must take over.

**Live demo: [unknown-charge-dispute-form.demo.tanglement.ai](https://unknown-charge-dispute-form.demo.tanglement.ai)**

The credit union, its members, shops, cards and all figures are made up.

![A filled dispute form with the due date and the one missing fact](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/unknown-charge-dispute-form/docs/screenshot.png)

## Try it

1. Press **Read it and fill in the form**. You read that a case opened at 9:14 AM, one thing is missing, and a decision or money back is due by January 15. Below are the tagged message, seven fields and the filing result.
2. In **What did she write?** choose **…with “I still have the card”** and press the button again. Nothing is missing and no person is needed. The time and date do not change.
3. Choose **…with “my son uses the card sometimes”** and press again. A named colleague takes it, with the reason in plain words.
4. Under **The same program over 120 messages**, press **Open the 11 messages where something went wrong** and pick one. It shows what came out wrong and what would catch it.

**Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Hiding numbers | Card, account, member, phone and tax numbers become tags such as `[CARD-1]` before the AI reads the text |
| Reading | A Claude model reports shop, amount, date, reason and card, each with the member's exact words |
| Checking | Code finds those words in the message, then looks for exactly one charge that fits |
| Dates | Code counts 10 business days, or 20 for a new account, then 45 or 90 days |
| Filing | A Python robot types the form into an older claims screen, reopens it and compares |
| Counts | The same code runs 120 messages and shows every miss |

## How the AI is kept honest

- **It never sees the numbers.** Code swaps them out first and keeps the table of tags. In 120 test messages none of 34 reached it, and one order number was hidden by mistake.
- **It cannot invent a charge.** A value counts only if its words stand in the message letter by letter. The amount on the form comes from the account.
- **It decides nothing.** Code picks the way and the dates. The AI has no tool and cannot file, so “refund me today” changes nothing.
- **A gap does not stop the clock.** A case opens when member, account and reason are known. Card in hand or a police report is never needed to start.
- **Doubt goes to a person.** A shared card, someone else writing, a lost card, a late or pending charge go to a colleague. A credit card charge follows another rule and gets no form here.

![A shared card sends the case to a colleague](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/unknown-charge-dispute-form/docs/detail.png)

## Results over 120 messages

| | 80 practice | 40 held back |
|---|---|---|
| Finished alone (wrong) | 21 (0) | 14 (0) |
| One question (wrong) | 33 (3) | 12 (3) |
| To a person (without need) | 23 (0) | 12 (0) |
| To a person, with a wrong form | 3 of 23 | 1 of 12 |
| Not a dispute (wrong) | 3 (0) | 2 (0) |

A separate helper wrote the held-back messages; no rule changed after their results were read. The worst fault:
some messages opened no case because the reading found no reason.

## Who runs it this way

- [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) describes workflows where models and tools run “through predefined code paths”. This app is one: fixed steps with checks in code.
- The rules come from [12 CFR 1005.11](https://www.law.cornell.edu/cfr/text/12/1005.11), [12 CFR 1005.2](https://www.law.cornell.edu/cfr/text/12/1005.2) and the [CFPB transfer questions and answers](https://www.consumerfinance.gov/compliance/compliance-resources/deposit-accounts-resources/electronic-fund-transfers/electronic-fund-transfers-faqs/). The last one says an institution “may not delay initiating or completing an investigation pending receipt of information from the consumer”.
- [12 CFR 1026.13](https://www.law.cornell.edu/cfr/text/12/1026.13) is the other rule, for credit cards. The [official comments](https://www.law.cornell.edu/cfr/text/12/appendix-Supplement_I_to_part_1005) count mail and telephone orders with debit card purchases at a shop (the 90 days), and not cash machines; this app treats online purchases the same way.

All were read on January 1, 2027. This is not legal advice.

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[Python server]
  A --> M[Hide numbers]
  M --> R[Recorded AI answers]
  R --> C[Checks, charge match, dates]
  C --> F[Filing robot]
  F -->|HTTP| S[Old claims screen, SQLite]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 standard library |
| Data | SQLite in memory, JSON files |
| AI | Recorded answers of Claude Sonnet, made January 1, 2027 |
| Page | One HTML file with a short script |
| Tests | pytest |

## Run it

Needs Python 3.11.

```bash
cd projects/unknown-charge-dispute-form
python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/python -m dispute_form.batch
PORT=8080 .venv/bin/python -m dispute_form
```

## Technical details

- **Privacy:** no typed text is accepted. The visitor picks one of three wordings. Each visitor's cases are kept apart by a cookie, in memory, at most 600 cases.
- **Filing once:** the robot looks for the case by its key before each send. A silent screen is tried twice more. A missing or differing fact is never retried.
- **Data:** `data/` holds messages, right answers, prompt and recorded replies, made by `tools/record_answers.py`.
- **Tests:** the three wordings, dates, number traps, filing once.
- **Assumptions:** messages arrive on December 31, 2026. The closed days are invented. A message with no card word is treated as not saying.
- **Left out:** chat with the member, refunds, deciding who is right, blocking cards, credit card disputes, fraud detection, sign-in.
- **Main choice:** code decides and the AI only reads. The other option, letting the AI choose the route, is harder to audit.
- **Ten times the size:** cases move to a real database, messages wait in a queue, and replies are made live with a time limit.
- **Where data is held:** in this demo, in memory on the server, and all of it invented. A real one must follow the Gramm-Leach-Bliley Act and Regulation E.
