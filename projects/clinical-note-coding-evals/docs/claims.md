# README claims

- "Version v2 is scored on the notes: 93.3% of expected fees are captured, and $8760 is billed without support." | src/codingevals/metrics.py:68 | `./run.sh eval eval v2` printed 93.3% and $8760; live page after Reset demo, v2
- "The scores do not come from a model." | src/codingevals/metrics.py:36 | ran eval on the live page: "0 model calls"; `evaluate` calls only the rule extractor
- "Each prompt version has a rule-based stand-in, so a run repeats exactly." | src/codingevals/extract.py:90 | `./run.sh eval report --check` printed "matches stored report"; test_evaluation_is_deterministic passed
- "A change is judged per code, not on one blended score." | src/codingevals/gate.py:22 | `./run.sh eval gate v4` failed per_code on D0274 and D1110
- "On the built-in notes, v4 moves overall F1 by less than half a point and is still blocked, because bitewing precision and cleaning recall fall." | src/codingevals/gate.py:33 | computed F1 0.8976 for v2 and 0.8932 for v4; gate v4 blocked, exit 1
- "The limit: a per-code drop under 2 points passes that check, and codes with fewer than 3 labelled examples are not checked one by one." | src/codingevals/gate.py:26 | read TOLERANCE, MIN_SUPPORT and the skip
- "Code checks the live model's reply." | src/codingevals/live.py:29 | called parse with an unknown code, a sentence 9 of 3 and a repeat: first two listed as rejected
- "Codes that break a billing rule are held." | src/codingevals/extract.py:79 | validate on D1110 with D4342 held both; live question held D0120, D0140 and D0150
- "The evidence judge is measured too." | src/codingevals/judge.py:25 | /api/overview: 41 sentences, agreement 0.9268, kappa 0.8505
- "It agrees with hand labels on 92.7% of 41 sentences." | src/codingevals/judge.py:35 | live page header showed 92.7% agreement
- "Below 90% agreement or a kappa of 0.7, the gate fails." | src/codingevals/judge.py:11 | read MIN_ACCURACY 0.90 and MIN_KAPPA 0.70; gate.py:19 adds the judge_calibration check
- "The live request fails on a complete reply that lists codes as objects instead of pairs, and on a reply with an empty list of choices or null text." | src/codingevals/live.py:35 | parse of {"codes":[{"code":"D0120","sentence":1}]} raised KeyError; a second reader got 500 for empty choices and null content
- "21 scenario templates generate 78 notes, each labelled with codes and the supporting sentence." | src/codingevals/data.py:182 | len(SCENARIOS) is 21; eval reports 78 cases

## Not run

- `cd projects/clinical-note-coding-evals` was not typed as such; the other commands were run from that folder.
- A live question to a gateway from the local copy: no gateway is set here. The live page's button was used instead.

## Pictures

Pending. Not taken in this batch.

## Unsure

Nothing.
