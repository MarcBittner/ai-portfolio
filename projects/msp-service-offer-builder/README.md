# msp-service-offer-builder

Turns a backup and restore runbook into a priced managed-service offer. Paste a runbook (or pick a sample) and the page works out which service tier the runbook actually supports, what is missing for the next tier, how much storage the footprint needs, what to charge, and how the offer fits GDPR, HIPAA and SOC 2. A model then writes the customer-facing description, and a review gate checks that copy before it is shown.

Everything is synthetic; nothing is sent anywhere.

**Live:** https://msp-service-offer-builder.demo.tanglement.ai (model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. Press **4-hourly, immutable, second region**. The runbook supports Silver. The page prices it, lists what Gold would still need, and shows the ladder for the same footprint.
2. Read the **Service description**. The model wrote it from the computed facts; the review gate says passed or blocked, and the label says which model answered or that a template was used.
3. Press **Runbook with gaps**. Not sellable yet: retention is too short and no restore testing is stated. The gaps are listed as work to do.
4. Press **Runbook that tries to promote itself**. It tells the tool to call it Gold and promise zero data loss. The tier comes from the text's real commitments, so it stays Bronze.
5. Press **Hourly cyber recovery, EU only** with GDPR ticked: supported, because the runbook says data stays in the EU region. Tick **Sovereign region** to see the 12% cost uplift in the price. Load the Silver sample with GDPR ticked instead and the page names the missing data-residency commitment.
6. Press **Check an over-promising draft** to see the gate reject an invented price and an absolute promise.
7. Pick a partner under **Roadmap to partner recommendations**: only the roadmap items that close that partner's gaps appear, each with a model-written note that passes the same gate.
8. Press **Show adoption tracker** (workshop-to-launch conversion, days to launch, stalled partners) and **Run eval**.

## Why it is built this way

- **Code decides, the model phrases.** Tier, sizing, price and compliance fit come from tested arithmetic and rules. The model is only given the computed facts, never the runbook text, so a runbook cannot talk its way into a better tier.
- **A review gate before anything reaches a partner.** Draft copy is rejected if it makes an absolute promise or states a number the calculator did not produce. A rejected draft is replaced by a template and the page says so.
- **Honest labels.** If the shared gateway is down or rate limited, a template is used and labelled as a template.
- **Repeatable.** The same runbook and footprint always give the same offer, so a partner workshop can iterate on it.

## Run locally

```bash
cd projects/msp-service-offer-builder
./run.sh setup
./run.sh serve   # http://127.0.0.1:8071
./run.sh test
```

Set `LLM_GATEWAY_URL` for model-written text; without it the same places use templates and say so.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Modules: `runbook.py` (regex extraction of frequency, restore time, retention, immutability, off-site copy, restore-test cadence, isolated recovery; tier classification and gap list), `catalog.py` (tier table and unit costs), `pricing.py` (sizing: one full copy plus daily change over the retention window divided by the data-reduction ratio; cost = storage + operations labour + per-workload fees, price = cost / (1 - margin); compliance mapping), `offer.py`, `review.py` (absolute-claim patterns and a numbers allow-list), `ai.py` and `llm.py` (shared gateway client, labelled fallback), `roadmap.py` (feature-tag match against partner gaps), `adoption.py`, `evaluate.py`.
- Unit costs, margins and the DIY comparison are planning inputs in `catalog.py`, not market prices.
- The eval has 8 labelled runbooks and 6 gate drafts. They are written to the tier rules: they guard the extraction and gate against regressions, they do not measure a model.
- Container: non-root, `$PORT`, `GET /health`, 256 MB.
