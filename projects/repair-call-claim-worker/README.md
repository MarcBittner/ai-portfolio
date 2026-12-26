# Repair call claim worker

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://repair-call-claim-worker-demo.tanglement.dev

![main screen](docs/screenshot.png)

A repair shop calls the company behind a vehicle service contract. The car is on the lift, and the shop needs to know what will be paid before it starts. Someone must check the contract, price each line and save an authorization in an older claim system. This demo does that work for five sample calls, including the bad moment when the claim system does not answer. All contracts, calls and amounts are invented.

## Try it

1. Press **Reset sample data**, then **Read the call**. The shop asks for a water pump, a timing belt and brake pads. The words used for the claim turn yellow. The result is "Not decided yet: exact odometer missing", because "just over 98,000, I think" is too rough for a contract that ends at 100,000 miles.
2. Press **Ask the shop**. The shop reads out 98,412. The result becomes "Authorize $876.00 of $1,807.00 asked". The table under it gives the reason and the clause for each line. The brake pads are denied.
3. Leave **Administrator's system** on "Saves it, but the reply is lost" and press **Authorize $876.00**. The call changes to "Write not confirmed". The authorization is in the administrator's table, but the worker does not know that. It gives the shop no number.
4. Press **Look it up, then finish**. The worker finds A-41201, sends nothing again and tells the shop the number. The administrator's table still has one row.
5. Press **Replay past calls**. Six calls that people already decided are run again: 3 same, 1 different amount, 2 left to a person, 0 opposite. In the different one, the person paid $285.00 more because they missed labor hours counted twice.

Step 5 gives those counts when no language model is connected.

## Why it is built this way

- **The model reads, code decides.** A model can turn a call into claim fields. Written rules check the contract and work out the money, so the same facts always give the same answer and each line names its clause.
- **Every value must be in the shop's own words.** Code looks for each quote and number in the call. If the model changes a number, drops a line or turns a rough mileage into an exact one, its reading is thrown away and written rules read the call. The screen says which of the two was used, and why.
- **After a lost reply, look first and send second.** The administrator's system in this demo saves whatever it is sent, twice if asked twice. So the worker notes the write before sending it. It then refuses to send again until it has looked up the contract and repair order. A second call about the same repair must wait too.
- **Doubt goes to a person.** A doubtful cause, a mileage that went down, a VIN that does not match and any amount over $2,500 go to an adjudicator. The worker does not deny a claim because of its cause.

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite, React 18, TypeScript, Vite.
- **How it is put together:** `reader.py` turns the call into fields. `rules.py` decides coverage and payment in whole cents. `store.py` holds the steps of a call. `admin.py` stands in for the administrator's system and has its own database file. `replay.py` compares the worker with past decisions.
- **Language model:** set `LLM_GATEWAY_URL` to an address that serves `/v1/chat/completions` in the OpenAI format. Without it, or when it fails, written rules read the call. These rules know the phrases in the sample calls and few others. A checked model reading is kept in memory, so the same call is not sent twice.
- **Tests:** the limits of each contract check, labor overlap, price caps, deductible and liability limit. Also wrong and broken model replies, a reply lost after saving, a write that never arrived, a saved amount that differs, and a second call about the same repair. `ruff`, `pytest`, `tsc` and `vitest` run in CI.
- **Shared by visitors:** everyone sees the same five calls. A restart or **Reset sample data** puts them back.
- **Not included:** live phone audio, sign-in, a real claim system, sending payments and a queue for adjudicators. The shop's answers are written in advance.

Run it:

```bash
docker build -t repair-call-claim-worker . && docker run --rm -p 8080:8080 repair-call-claim-worker
```
