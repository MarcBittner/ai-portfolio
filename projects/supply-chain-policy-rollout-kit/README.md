# supply-chain-policy-rollout-kit

The first weeks of putting a dependency-risk scanner into a customer's company, as one small app. It reads the customer's manifests (a `requirements.txt` or a `package.json`), scores every direct and transitive dependency, cuts the alert noise, turns a plain-English request from the customer into a checked rule, delivers alerts to their channel with a signed webhook, and writes the onboarding playbook.

The customer is fictional and bundled in the app: three repositories (a payments API, a web dashboard that is shipped to customers, a data-jobs repo), 27 invented packages with advisory data, and a record of which packages a reviewer decided really needed a person. Nothing real is read, scanned or sent.

**Live:** https://supply-chain-policy-rollout-kit.demo.tanglement.ai (synthetic data only; model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. **Scan** `payments-api`. Block verdicts land on a look-alike package that imitates a popular one, a package whose install script reaches the network, and a reachable critical advisory. Press **Why?** on one: the model explains it in two sentences, code rejects any reply that invents a number or a link, and the page says which tier answered.
2. Press **Tune alerts**. Thirty-five raw alerts become thirteen that need a person (63% fewer). Precision goes from 0.375 to 0.889 against the hand-labelled outcomes, and recall drops from 1.0 to 0.889: the tuner misses one real problem, an AGPL package in the repo that is shipped to customers, and raises one that was not needed. Both are named on the page.
3. Pick the customer's first request ("anything copyleft in a repo we ship to customers needs a ticket"), press **Draft rule**, then **Dry-run**. The new rule adds one alert, recall returns to 1.0 and the repo that is not shipped is untouched. **Try approving as the engineer**: refused. Apply it as the customer's security lead.
4. In **Send alerts**, send the first page-level alert: HTTP 200 and a message in the channel. Send it again: `duplicate`, nothing posted. Send a tampered body: HTTP 401.
5. **Generate playbook**: scope, policy in force (your new rule included), routing, open items, exceptions, rollout steps. Download it as Markdown.

Paste your own `requirements.txt` or `package.json` in step 1. Packages outside the bundled advisory index are listed as not scored, never guessed at.

## Why it is built this way

- **Verdicts are code.** Rules are data in one small condition language (twelve fields, six operators); the shipped policy and the customer's rules use the same interpreter.
- **The model drafts and explains, code checks.** A drafted rule is accepted only if every field and operator is on the allowed list; otherwise a keyword mapper answers, and if that has nothing the engineer edits the JSON. Explanations that mention a number not in the facts, or a link, are replaced by a template and labelled so.
- **Tuning is scored, not asserted.** The outcomes were labelled by hand in `truth.py`, separately from the routing code, and the tuner is allowed to be wrong.
- **A customer rule needs a customer approver.** The engineer who wrote it cannot approve it.
- **Signed delivery.** HMAC-SHA256 over the raw body, a delivery id for idempotency; the same receiver is a real endpoint (`POST /hooks/alerts`).

## Run locally

```bash
cd projects/supply-chain-policy-rollout-kit
./run.sh setup && ./run.sh serve      # http://127.0.0.1:8072
./run.sh test && ./run.sh lint
```

Set `LLM_GATEWAY_URL` to use the shared gateway; without it every model-written text is a labelled template.

## Technical details

- Python 3.11, FastAPI, one static page; state is in memory per `x-session` header (50 sessions kept).
- `scan.py` manifest parsers, transitive resolution, rule validation and interpreter; `tune.py` routing and scoring; `rulegen.py` model draft plus keyword fallback; `explain.py`; `hook.py` signing and idempotent receiver; `playbook.py`; `data.py` and `truth.py` the synthetic estate and labels.
- Advisory ids are of the form `SYN-2026-nnnn`; package names are invented.
- Endpoints: `GET /health`, `POST /api/scan`, `/api/explain`, `/api/rule/draft|dry-run|apply`, `GET /api/alerts`, `POST /api/webhook/send`, `POST /hooks/alerts`, `GET /api/playbook`, `/api/playbook.md`.
- Container: `python:3.11-slim`, non-root, `$PORT`, 256 MB (`oracle.conf`).
