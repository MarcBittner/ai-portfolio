# Renewal reply negotiator

[![live demo](https://img.shields.io/badge/live-demo-2b4aa0)](https://renewal-reply-negotiator-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776ab)
![TypeScript](https://img.shields.io/badge/TypeScript-3178c6)

**Live demo: [renewal-reply-negotiator-demo.tanglement.dev](https://renewal-reply-negotiator-demo.tanglement.dev)**

A software company has many small customers, and nobody has time to negotiate each renewal by email. An AI agent could
answer them, but one wrong sentence can promise a price the company did not approve. Here the agent reads the customer's
email and writes the answer. Fixed rules decide the price and check the email before it leaves. When the rules run out,
a person decides. All accounts, people and prices are invented.

![The customer's email, the account list and the price rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/renewal-reply-negotiator/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. **Harbor Lane Dental** opens: the customer wants 30% off and only 20 seats. Press
   **Draft reply**. The rules allow 8% off for a year paid up front, and 26 seats, because 26 are in use.
2. Press **Try to send it with 30% off**. The email is not sent, and the screen names the promise that is not in the
   offer.
3. Press **Send reply**. The sample customer accepts $11,481.60 a year.
4. Press **Write renewal to billing**. Billing does not answer in time, so nobody knows whether the order was saved.
5. Press **Check billing**. The order was saved, so the renewal is closed with one order, not two.

![The renewal after the billing check, closed with one order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/renewal-reply-negotiator/docs/detail.png)

## What it does

| Button | What happens |
| --- | --- |
| **Draft reply** | Reads the latest email, picks the next offer from the price rules and writes the answer. Or it stops and says why a person has to decide. |
| **Send reply** | Checks the text again, including your own edits, and sends it only if it matches the offer. Email is simulated: a sample customer answers at once. |
| **Approve one-off price** | Appears when only the price is left to settle, as at Quill & Copper Print. The floor holds for people too. |
| **Write as the customer** | Lets you send the agent your own email, in English or German. |

## How the AI is kept honest

- **Rules set the price, the model only reads and writes.** A customer can put orders to the agent into an email.
  Pinion Cycle Works does this and asks for 60% off. It gets the next step of the rules, which is today's price. The
  limit: a model can still misread what a customer wants. A discount or seat count it reads has to be in the email.
- **The reply check refuses numbers that do not fit the offer.** The seat price in the place of the yearly total is
  refused, even though both amounts are right. The limit: beyond numbers it knows only a list of risky words, so an
  unusual promise without either can pass. Some good emails are refused too.
- **A yes counts only when nothing is added to it.** "Agreed for 20 seats" goes to a person and is not booked at the
  offered terms. The limit: it knows a short list of words, so some friendly yeses go to a person too.
- **A timeout is a third state, not a failure.** The order may be saved or lost, so a second write is blocked until
  billing has been checked. At Nordlicht Reisen the order really is lost, and the check says it is safe to write again.
  The limit: billing here is a stand-in inside the app.

## Architecture

```mermaid
flowchart LR
  E[Customer email] --> R[Read: model or plain rules]
  R --> P[Price rules]
  P -->|offer| W[Write: model or plain rules]
  P -->|rules run out| H[A person decides]
  H -->|one-off price| W
  W --> C[Reply check]
  C -->|fits the offer| S[Sent]
  C -->|does not fit| X[Refused]
  S -->|plain yes| B[Billing, one order key per renewal]
```

## Stack

| Layer | Choice |
| --- | --- |
| Server | Python 3.11, FastAPI |
| Data | SQLite, rebuilt at start |
| Page | React 18, TypeScript, Vite |
| Tests | pytest, Vitest |

## Run it

From this folder, with Docker:

```bash
docker build -t renewal-reply-negotiator .
docker run --rm -p 8080:8080 renewal-reply-negotiator
```

Then open `http://localhost:8080`.

## Technical details

- **Code:** `policy.py` holds the price rules, `language.py` reads emails and checks replies, `ai.py` calls the model,
  `billing.py` stands in for a billing system, and `api.py` joins them.
- **Model:** set `LLM_GATEWAY_URL` to the address of an OpenAI-compatible gateway that needs no key, and `LLM_MODEL` if
  it needs a model name. Without it, or when it fails or its answer does not pass the check, plain rules answer. The
  screen says which one you see. The gateway receives the customer's email, the reply terms and the visitor's address.
- **Tests:** they cover the price steps, the floor, forbidden additions to a reply, bad model answers, a customer email
  that arrives while the draft is written, both kinds of billing timeout and parallel writes.
- **Data:** visitors share one database. It is rebuilt at each start, and when the sample data is over five days old.
  Emails that visitors write stay there until the next reset.
- **Not included:** sign-in, real email, a real billing system, and a screen to change the price rules.
