# grid-inspection-pilot-desk

A pilot kit for an inspection-AI product sold to power utilities: size the work on the discovery call, prove the model on the customer's own labelled photos, push approved findings into their asset system, and answer the security review from facts you can cite.

**Live:** https://grid-inspection-pilot-desk.demo.tanglement.ai (synthetic data, no sign-in)

## Try this (about three minutes)

1. Open the page. A transmission utility that flies helicopter surveys is selected. Press **Size the pilot**: days of integration work, calendar weeks, reviewer hours saved per month, and what is out of reach. Press **Write the call note** for a two-sentence summary a model writes and code checks.
2. Switch the customer to the **distribution utility** (drone photos on a local share, a different asset system, thermal imagery) and size it again. The effort grows and thermal imagery shows up under "out of reach".
3. Open **Pilot validation** and press **Run the pilot on this sample**. First the data reality: how many asset ids in the export match the GIS register as exported, what the proposed fixes recover, photos taken far from their asset, duplicate rows. Then per-class precision and recall at the threshold that meets the reviewers' precision target, with a verdict per class. Change the threshold and watch recall trade against reviewer load. The map shows correct findings, false alarms and missed defects along the line.
4. Open **Work orders**, press **Propose**, tick two or three, tick *make the first send fail* and *send twice*, press **Send approved**. You see a 503 then a retry that succeeds, and the second send suppressed as a duplicate. Untick those, tick *tamper*, send again: the signature check rejects it. Unticked orders are never sent.
5. Open **Security review** and click the first question. The answer cites the fact it used. On the third question the small model often cites a fact id it was not given: the draft is rejected, the deterministic answer is shown and the label says why. Click the last one (a contract question): nothing in the table covers it, so the desk declines.
6. Open **Eval** for the numbers behind all of this.

## What it shows

- **Scoping is arithmetic, not a vibe.** Effort comes from a table keyed on the customer's storage, GIS and asset system, plus a data-quality bill taken from their own export. The model only phrases it.
- **The pilot is run on the customer's own labelled sample.** Findings are joined to their asset register before they are scored, because that join is where real projects stall. A class that misses its target is reported as a request for more labelled imagery.
- **Nothing reaches the customer's system without a human.** Work orders are proposed per asset, approved by a reviewer, signed, and sent with an idempotency key so retries cannot duplicate.
- **It says "I do not know".** Security questions are answered from a table of facts; a question the table does not cover is declined and sent to a person. A model draft that cites a missing fact id or states a number that is not in the facts is thrown away, and the label says so.
- **Honest model label.** Every model-written line says which tier answered. The shared gateway's CPU fallback model is small; when no model answers, the deterministic text is shown and labelled.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8033
./run.sh test
./run.sh eval     # prints the tables and writes eval-report.md
```

Set `LLM_GATEWAY_URL` to use a model; without it everything works with deterministic text.

## Technical details

- Python 3.11, FastAPI, standard library otherwise, one static page. State is in memory; samples are regenerated from a seed.
- `data.py`: two seeded samples of 240 images each. Each image gets a reviewer label (or none) and a noisy model output: per-class recall from 0.55 to 0.90, 8% false alarms, 4% wrong-class labels, confidence drawn from class-specific distributions. The distribution sample injects messy asset ids (45%), unknown assets, GPS outliers (12%), duplicate rows and missing timestamps; the transmission sample is nearly clean. The generator records what it injected.
- `quality.py`: normalises asset references (prefix, zero padding), joins to the register, flags photos more than 75 m from their asset, drops repeated image ids and repeated detections. It does not read the injected-issue record.
- `validate.py`: scores by (image, class); a wrong class is a false alarm and a miss. Threshold sweep 0.30 to 0.95; the operating point is the highest recall that still meets the precision target. Per-class verdict: ready, needs tuning (recall under target), or out of reach (under 70% of the target).
- `scope.py`: effort table in days per integration, data-quality remediation from the report, 1.5 effective engineers, hours saved at 90 s per image by hand against 1 s plus a 30 s review of each flagged image. These numbers are this demo's assumptions, to be replaced with a real product's.
- `workorders.py`: one order per asset, priority from the worst class, idempotency key from the asset and its findings, HMAC-SHA256 over the body, up to 3 attempts with 1, 2, 4 s waits (recorded, not slept), and a simulated receiver that verifies the signature, dedupes on the key and can answer 503 once.
- `facts.py`: 17 facts, retrieval by word overlap weighted by rarity (first six letters of each word), decline below a score of 2.4, second fact only if within 70% of the first.
- `narrate.py`: gateway call (max 60 tokens) plus the check: at least one cited id, all ids among those given, every number present in the facts. The memo must also cite the weakest-class line.
- `evaluate.py`: 28 questions (16 dev, 12 held-out; 3 of the 12 are out of scope), data-quality precision and recall against injected issues over 16 samples, 64 delivery-safety checks, pilot precision. Gates are in the output; a test weakens retrieval to show the gate can fail.
- Limits: the facts, questions, generator and checks were written together, so the Q&A rows measure consistency, not coverage of real security reviews. One held-out out-of-scope question ("Can you promise delivery in two weeks?") is answered from the accuracy-guarantee fact; it is left in the set and listed as a miss. One retrieval fact (the outage-retry wording) was changed after a held-out question missed it, so that question is no longer a clean held-out example. Samples of 240 images are noisy: per-class numbers move between seeds.
- Deploy: Dockerfile, `$PORT`, `GET /health`, 256 MB. Guided gateway requests are in `projects/llm-gateway/prewarm.jsonl`.
