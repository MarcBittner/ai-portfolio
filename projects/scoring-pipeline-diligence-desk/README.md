# scoring-pipeline-diligence-desk

A ranking job scores creators with a "momentum" number. It crashes, it ranks the wrong people, and it was patched by hand. This is the review a fractional technical lead runs in the first two weeks: find what crashes, rank the risks, harden the job, show the before and after, and write the talking points a founder can use with investors.

**Live:** https://scoring-pipeline-diligence-desk.demo.tanglement.ai (synthetic creators only).

## Try this (about 3 minutes)

1. Press **Run technical review** with all seven defect boxes ticked. The inherited job crashes and no creator gets a score. The "What crashes" table names the real exceptions, grouped by signature, with the creators that cause them.
2. Read the **Risk register**. Each finding has an id (F-1, F-2, ...), the evidence, impact times likelihood, and when to fix it: weeks 1-2, by day 30, by day 90. The order is computed, not written by a model.
3. Compare **Inherited job vs hardened job**. The hardened job completes, leaves stale creators unscored on purpose, and its ranking agrees with the same job on a defect-free feed (0.89 rank correlation on the demo feed with every defect at once). Its property tests pass: scores stay in 0-100, same input gives same scores, row order and re-delivered rows change nothing.
4. Untick everything except **unit drift** and run again. The inherited job does not crash. It completes and quietly produces a wrong ranking (rank agreement 0.54). That silent case is the dangerous one.
5. **Write talking points.** A model phrases four lines for a non-technical investor from the top findings. The page says which model answered. Code rejects any finding id that does not exist and any number that is not in the register; a rejected answer is replaced by a plain template.
6. Read the **eval table** at the bottom: each defect injected alone across three seeds, whether the review found that class and nothing else, and zero false findings on clean feeds.

## Why it is built this way

- **Code decides, the model narrates.** Detection, scoring, ranking of risks and every number are plain tested functions. The model only phrases the investor points, and its output is validated.
- **The failure is real, not scripted.** The crash table comes from running the inherited scorer on the data and reading the exceptions it raises.
- **Silent failures count more than loud ones.** Unit drift, duplicates and a bot spike produce no error at all. The review measures them by how much the ranking moves.
- **Fix, then prove.** The hardened job is judged on properties (bounds, determinism, order independence, idempotency) and on agreement with a clean run, not on "it did not crash".
- **Honest labels.** The page says which model wrote the brief, or that a template did.

## Run locally

```bash
cd projects/scoring-pipeline-diligence-desk
./run.sh setup
./run.sh serve          # http://127.0.0.1:8061
./run.sh test
./run.sh eval gate      # exit 1 if the review misses a class or reports a false finding
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database. Reviews are pure functions of `(defects, seed)` and cached in memory. Container serves `$PORT`, `GET /health`.
- `data.py`: 24 creators x 30 days, one row per day (views, followers, engagements, source, ingestion day), seeded. Seven switchable defects: duplicate deliveries, missing or negative counts, zero followers, a source reporting in thousands from day 23, two creators with no data for the last six days, a creator whose views jump 60x for three days, and rows ingested four days late and appended out of order.
- `pipeline.py`: the inherited score is `0.5 * view growth + 0.3 * follower growth + 0.2 * engagement rate * 10`, windows taken by list position, min-max scaled across creators, and the whole batch dies on the first exception. The hardened version dedupes on `(creator, day)`, quarantines invalid rows, sorts by date and windows by date, corrects a unit drop of about 1000x for the source that has it, replaces views above 10x the creator's median, backfills zero follower counts, leaves creators with no recent data unscored, clips growth terms, and scales by rank so one outlier cannot stretch the others. Float totals use `math.fsum`.
- `checks.py`: `detect` returns at most one finding per defect class with creators and a count; `crash_clusters` runs the inherited scorer per creator and groups exceptions by type and line; `properties` runs bounds, determinism, shuffle and re-delivery tests against either job.
- `risk.py`: impact from a fixed rubric (1-5), likelihood from the share of creators affected (1-5), risk = impact x likelihood, ties broken by impact then a fixed order; phases at risk 15 and 9.
- `advisor.py`: facts for the top three findings go to the shared gateway (`LLM_GATEWAY_URL`, 170 max tokens). The reply is accepted only if every `F-n` exists and every number is in the facts; otherwise the template is shown with the reason. Gateway tier is shown; offline is never presented as a model.
- `evalrun.py`: each defect alone x seeds 7, 11, 23, plus clean feeds and all defects together. Gate: every class found, no other class flagged, 0 false findings on clean feeds, hardened rank agreement at least 0.85. `eval/stored-report.json` is compared with a fresh run in the tests.
- Limits: the defects and the detectors were written together, so the eval guards the review rather than measuring it on real feeds. The score formula is invented for the demo and is not any real product's.
