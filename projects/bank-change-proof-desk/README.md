# Bank Change Proof Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bank-change-proof-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Django 5.2](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

A supplier or fund writes that it has a new bank account. If the mail came from a thief, the next
payment is gone. This desk shows a reviewer which proofs a thief with one stolen mailbox could
have faked, what to check next, and whether the payment may go.

**Live demo: [bank-change-proof-desk-demo.tanglement.dev](https://bank-change-proof-desk-demo.tanglement.dev)**

The payees, people, accounts and answers are invented. No money moves.

![A payment on hold although four checks came back good](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bank-change-proof-desk/docs/screenshot.png)

## Try it

1. Open the page. **Harrow Point Credit Fund II LP** has four good answers on file and is still on **Hold**.
2. Press **Show what this thief could have faked**. The page moves to **What if a thief holds...** with the mailbox of Dana Okafor picked. The four answers are struck out. The call back falls too, because that phone number came from the same mailbox three days ago.
3. Under **What to check next** press **Contact** for `Phone number in the signed 2021 agreement`. The other signer says no, and the case turns to **Stop, do not pay**.
4. Open **Bellmere Freight Systems, Inc.** Its bank lookup timed out. Press **Ask again: Bank data service**, then **Contact** for `Switchboard number in the vendor contract`. The case is proven. Press **Fill in the new account**, then **May this be paid?** The answer is **Release**.
5. Under **Judge your own case** edit the lines and press **Judge this case**. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Waiting for a decision | The cases with amount and state |
| What if a thief holds | Strikes out what a thief could have sent through the channels you pick |
| What to check next | The open checks, with what a good answer would change |
| Last look before the payment goes | Compares the account in the payment file with the case as it stands now |
| The payee's form | The page behind the emailed link, for a US account or an IBAN |
| Judge your own case | Reads a case from text, one fact on a line |

## Why it is built this way

- **Good answers are not counted, they are traced.** A contact changed through a mailbox in the last 90 days falls with that mailbox. The 90 days are a chosen limit, and a thief who waited longer would pass it.
- **Two things need proof.** The account belongs to the payee, and a listed signer confirmed this exact account. Both must survive the loss of one channel. Two channels stolen together are outside this rule.
- **Doubt does not count as a yes.** A timeout, a similar name or a test deposit adds no proof. A no from the payee stops the case, also when a later call says yes.
- **A changed account loses its proof.** Answers belong to the account they were given for. If the payee's form brings another number, earlier answers stop counting and the last look says hold.
- **An old view cannot decide.** Each change locks the case and compares its version. When two people press at once, the second is told that the case has changed.

![The case after the call to the number in the signed agreement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bank-change-proof-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  R[Reviewer page in Vue] --> D[Django API]
  P[Payee form behind a one-time link] --> D
  S[Payment system with an API key] -->|may this be paid| D
  D --> L[Lock the case and compare its version]
  L --> Q[(PostgreSQL)]
  D --> U[Proof rules]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, Django 5.2, Gunicorn |
| Page | Vue and TypeScript, built with Vite |
| Data | PostgreSQL with row locks |
| Tests | pytest against a real PostgreSQL, Vitest for the wording |

## Run it

Needs Docker.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/bank-change-proof-desk
docker build -t bank-change-proof-desk .
docker run -p 8080:8080 bank-change-proof-desk
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** each visitor gets a separate copy of the cases. A copy older than 24 hours is deleted when the next new visitor arrives, and a restart deletes them too. What you type is stored in that copy. Do not enter real bank details.
- **Payee form:** a link works once, and a new link ends the one before. The page names the payee and nothing else on file.
- **API:** `POST /api/v1/release` gives the same last look to a payment system. The key opens one visitor's cases.
- **Account numbers:** routing numbers and IBANs are checked by their check digits. That finds typing mistakes, not fraud.
- **Sample answers:** calls and bank lookups in the sample are written in advance, for the account the case opened with. If you send another account through the payee's form, you enter the answers yourself. No provider is connected.
- **Tests:** they cover the proof rules, the timeout and its recovery, a changed account, text that could be misread, a used link and four people pressing at once.
- **Limits:** 12 cases, and 10 channels in a case.
- **Not included:** sign-in, sending mail or messages, and webhooks.
