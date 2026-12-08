# prototype-ab-significance-lab

When a founder hands you a fuzzy idea and a week, the useful question at the end of the week is not "does it demo?" but "is version B actually better than version A, or did we get lucky on the examples we tried?" This lab answers that for one concrete job: labelling short messages (support email, inbound leads, invoice lines).

Two working prototypes label the same cases. A is a short hand-written keyword list, the kind written on day one. B is a classifier learned from 120 labelled examples. You choose how many cases to label, and the page shows accuracy with honest intervals, the cases where they disagree, a paired significance test, and how many cases you would need to be sure. Then you can add a third prototype, a model behind the shared free LLM gateway, and see that 12 cases is nowhere near enough to rank it.

**Live:** https://prototype-ab-significance-lab.demo.tanglement.ai (synthetic messages; no real data).

## Try this (about 3 minutes)

1. Press **Support inbox triage**. At 200 cases B is right about 85% of the time and A about 62%. The verdict is "B is better" with a tiny p-value and an interval that stays above zero.
2. Press **20 (a day)**. Same two prototypes, 20 cases: the page says "not enough evidence yet" and tells you how many cases to label to confirm a gap this size. This is the point of the lab: a small sample can look convincing and prove nothing.
3. Switch to **Inbound lead qualification** and slide between 60 and 200 cases. The verdict flips from "no significant difference" to "B is better" as the evidence accumulates.
4. Press **Run model on 12 cases**. A shared free model labels 12 messages. The page names the tier that answered (a small CPU model is labelled as such), scores unusable replies as wrong, and shows that the interval against B is wide.
5. Press **Run the A/A and power check**. Two equal classifiers trained on different data should rarely be called different, and the real B-over-A gap should be detected almost every time. Both rates are gated.

## Why it is built this way

- **Compare on the same cases.** Both prototypes score the same messages, so the test uses only the cases where they disagree (exact McNemar), plus a paired bootstrap interval for the accuracy gap.
- **Say how much evidence is missing.** The page reports the number of cases needed to confirm the observed gap at 80% power.
- **The test is tested.** The A/A check measures how often the test cries wolf, and a known-value check pins the exact p-value.
- **A model answer counts only if it is usable.** A reply that names no label, or names two, or comes from the offline tier, is scored wrong and counted.
- **Honest labels.** If a fallback model answered, the page says so.

## Run it

```
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn abl.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to enable the model prototype. Without it the page says no gateway is configured; everything else runs offline.

## Technical details

- Python 3.11, FastAPI, one static page; standard library for statistics. Container listens on `$PORT`, `GET /health`, 192 MB.
- `data.py`: seeded generator, three vocabularies, two true words (or one, 40% of the time) plus noise and a distractor word from another class in half the messages. Labels come from the generator, not from either prototype.
- `variants.py`: first-match keyword rules using the first three words of each class; multinomial naive Bayes with add-one smoothing trained on 120 cases.
- `stats.py`: Wilson interval, exact two-sided McNemar test, paired bootstrap (2000 resamples, seeded), McNemar normal-approximation sample size. The verdict needs p < 0.05 and a bootstrap interval that excludes zero.
- `llm.py`: gateway call with a 6-token cap, one label per reply, four parallel requests, six model runs per visitor.
- `evaluate.py`: 200 fresh datasets per idea; A/A false-positive rate must stay at or under 15% (nominal 5%, inflated because two models trained on different data differ by more than test-set luck), A-vs-B detection at 200 cases at or above 60%.
- Limits: the data is synthetic and easy to separate with the right vocabulary; the model comparison uses 12 cases because the free CPU model is slow, which the page says.
