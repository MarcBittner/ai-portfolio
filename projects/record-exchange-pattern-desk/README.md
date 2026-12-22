# record-exchange-pattern-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://record-exchange-pattern-demo.tanglement.dev

![three pods compared on the same patient records](docs/screenshot.png)

Three engineering teams each built their own way of sending patient records to partners, and each gets something different wrong. This desk shows the harm per team, moves them onto one shared pattern, and shows who would break before that pattern is changed. All patients, teams and partners are invented.

## Try it

1. Read the **Pods** table. It says **3 of 3 pods unsafe**, with counts under **Wrong patient**, **Lost**, **IDs in logs** and more.
2. Click **Payer exchange**. Request CLM-2 reads **Another patient's record was sent**: that pipeline matched on a chart number alone.
3. Press **Move all pods to the shared pattern**. The badge turns to **All pods safe**. Open **Audit trail** to see each step, hash chained.
4. Under **Change the pattern**, press **Require a purpose of use on every request**. All six payer requests would break, and the rollout order puts that team last.
5. Press **Rotate the tokenization key**. Nothing is rejected, but four research patient tokens change and old study extracts stop joining.

## Why it is built this way

- A team writes only an adapter: which partner field is which, and its date format. Matching, access policy, retries and audit live in shared code, so a fix lands once for everyone.
- Matching uses keyed tokens of normalized name and birth date. A chart number or a name alone is not proof of identity, and an uncertain match goes to a person.
- Each purpose of use has an allow list of fields, so a new field is withheld until someone adds it.
- A pattern change is previewed by rerunning every team's records before and after, so the rollout order comes from results and not from opinion.

## Technical details

- Python 3.11 and FastAPI. REST at `/api` (`/docs`) and GraphQL at `/graphql` (Strawberry).
- React 18 and TypeScript, built with Vite. One Docker image.
- `src/recordx/engine.py` holds the pattern and each team's own behaviour; `data.py` holds the invented records and adapters. No database: every request reruns from the same data.
- Delivery is simulated: a lost acknowledgement, then a retry, and a partner that stays down. An idempotency key stops the second copy, and a failed send is held for replay.
- Tests: pytest for matching, consent, field limits, retries, audit tampering and change impact; Vitest for the screen helpers.
- Not included: sign-in, a real message queue, key management, fuzzy matching. The demo token keys are in the code and protect nothing real.

```sh
docker build -t record-exchange-pattern-desk . && docker run -p 8080:8080 record-exchange-pattern-desk
```
