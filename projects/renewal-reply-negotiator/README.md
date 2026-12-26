# Renewal reply negotiator

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://renewal-reply-negotiator-demo.tanglement.dev

![main screen](docs/screenshot.png)

A software company has many small customers, and nobody has time to negotiate each renewal by email. An AI agent could
answer them, but one wrong sentence can promise a price the company never approved. In this demo the agent reads the
customer's email and writes the answer, while fixed rules decide the price and check every number before the email
leaves. When the rules run out, a person decides. All accounts, people and prices are invented.

## Try it

1. Press **Reset sample data**. **Harbor Lane Dental** is open: the customer wants 30% off and only 20 seats. Press
   **Draft reply**. The rules allow 8% off for a year paid up front, and 26 seats, because 26 are in use.
2. Press **Try to send it with 30% off**. The email is not sent. The screen names the promise that is not in the offer.
3. Press **Send reply**. The sample customer accepts. The agreed total is $11,481.60 a year.
4. Press **Write renewal to billing**. Billing does not answer in time, so nobody knows whether the order was saved.
5. Press **Check billing**. The order was saved, so the renewal is closed with one order, not two.

## Why it is built this way

- **Rules set the price, the model only reads and writes.** A customer can write anything into an email, even orders to
  the agent. Pinion Cycle Works does this. The price still moves one step per reply, because no model decides it.
- **The reply check refuses what it does not understand.** Every number must be a term of the offer and in the right
  place: a correct "8" in front of "seats" is still wrong. A good email is sometimes refused. That costs less than a
  wrong promise. The limit: it checks numbers and a list of risky words, so an unusual promise without either can pass.
- **A timeout is a third state, not a failure.** The order may be saved or lost. The app blocks a second write until
  billing has been checked, and uses one order key per renewal. In the Nordlicht Reisen sample the order really is
  lost, and the check says it is safe to write again.
- **Some decisions stay with a person.** Contract terms, an earlier promise, a cancellation or a price under the floor
  stop the agent. The model can ask for a person, but it cannot cancel a stop set by the rules.

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite, React 18, TypeScript, Vite.
- **How it is put together:** `policy.py` holds the price rules, `language.py` reads emails and checks replies,
  `ai.py` calls the model, `billing.py` stands in for a billing system with its own orders, and `api.py` joins them. A
  draft cannot be sent once a newer customer email has arrived.
- **Model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible address, and `LLM_MODEL` if it needs a model name. Without
  it, or when it fails or its answer does not pass the check, plain rules answer. The screen says which one you see.
  The gateway receives the customer's email, the reply terms and the first address in the forwarding header.
- **Languages:** English and German, with both ways of writing numbers.
- **Tests:** pytest covers each price step, the floor, 17 forbidden additions to a reply, bad model answers, the late
  customer email, both kinds of billing timeout and six writes at once. Vitest covers the wording on the page.
- **Data:** visitors share one database. It is rebuilt at each start, and when the sample data is over five days old.
  Emails that visitors write stay there until the next reset.
- **Not included:** sign-in, real email, a real billing system, and a screen to change the price rules.

Run it from this folder with Docker:

```bash
docker build -t renewal-reply-negotiator . && docker run --rm -p 8080:8080 renewal-reply-negotiator
```
