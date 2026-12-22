# How the scoring avoids fooling itself

## Decisions fixed in advance

Written 2026-12-22 00:09 PT, before any rule had been fitted or scored on 2025 or 2026 rows. Nothing below is changed after seeing results. Any later change is listed under "Changes after fixing", with the reason.

What had been seen by then: an earlier crude run of another cut on the same file (train 2023-2024), per-type row counts, per-type approval rates for 2019-2024, and the yearly approval rate of the whole file.

1. **Split.** Train on review years 2019 to 2024. Test on 2025 and 2026. Rule finding reads a file that holds the train rows only.
2. **Case type.** Treatment category and subcategory, as the file gives them.
3. **Cases in scope.** A case needs at least 200 characters of facts after the verdict cut. A case with less goes to a person. Coverage is counted over all later cases of the type, with or without facts.
4. **Model criteria** are written and labelled for eight types: Weight Control, RTC, Biologics, Viscosupplement Injection, Diabetic Medication, Hormones, MRI, Genetic/Genomic Test. Their verdict comes from the model-criteria rule. The keyword rule is shown beside it for comparison and never chosen after the fact. Every other type uses the keyword rule.
5. **Rule.** A decision tree of depth 3, at least 25 train cases in a leaf. A leaf approves alone only when at least 90 % of its train cases were approved. Every other leaf sends the case to a person.
6. **Target floor** 0.90. A wrong approval here costs money, not care. 0.95 is shown beside it for the same rules; rules are not refitted for it.
7. **Floor** is the lower end of the 95 % Wilson interval on the precision of the approvals the rule made on later cases. With no error it takes 35 cases to reach 0.90.
8. **Verdicts.**
   - No data: fewer than 30 later cases with facts, or fewer than 50 train cases.
   - Do not automate: approval rate moved more than 10 points between train and test (two-proportion test, p < 0.01); or the rule approves nothing; or the rule is no more precise than approving everything.
   - Run alone (approve only): floor at or above the target and above the precision of approving everything. Also when approving every case of the type already has a floor at or above the target; the rule is then "approve every case".
   - Suggest to a person: more precise than approving everything, floor under the target.
9. **Many types at once.** Some passes can be luck. The floor with a Bonferroni correction for the number of types tested is shown beside the plain one.
10. **Never deny.** The only automatic action is approve.

## Changes after fixing

1. **A bug against decision 8, found on the first scored run (Dec 22, 00:27 PT).** The code tested "approving every case of the type" on the cases with facts only. Weight-loss drugs came out green that way: 256 of 266 right, floor 0.932. Over every later case of the type, which is what was written, approving everything does not reach 0.90. The code now does what was written. The change can only make the gate stricter.

## What keeps a score from fooling itself

| Risk | What is done | Where to check |
|---|---|---|
| Rules tuned on the test rows | `ingest` writes `train.jsonl` and `test.jsonl`; rule finding is handed the train file only. A test runs it with no test file present. | `build.learn_step`, `tests/test_app.py` |
| The verdict left in the facts | Only sentences about the patient with no judgement word are kept. A word classifier is scored on kept, removed and whole text. | `cut.py`, `leak.py` |
| A gate that passes noise | Train labels are shuffled and no learned rule may turn green, on invented and on real data. | `tests/test_gate.py`, `tests/test_real_data.py` |
| Invented criteria | Each question carries a quote that code finds word for word in that review, or it is dropped. 77 kept, 0 dropped. | `criteria.verify` |
| Bad labels | 50 random case and question pairs read against the text: 45 agree. | `data/dmhc/agreement.json` |
| Many kinds tested at once | A Bonferroni floor is shown beside the plain one. | `engine.build_map` |

## Results, built 2026-12-22

**California reviews.** 13,398 earlier rows, 3,268 later rows, 2,051 of the later rows with no usable facts. 24 kinds have at least 30 later cases: 1 may run alone, 3 may suggest, 1 should not be automated, 19 have too few later cases with facts.

**New York appeals.** 14,576 earlier and 4,890 later rows. 10 kinds have at least 30 later cases: 0 may run alone, 3 may suggest, 6 should not be automated, 1 has too little data.

**Verdict leak probe** (word classifier, trained on 5,575 reviews, scored on 1,373 from 2024, AUC): request line only 0.731, kept facts 0.826, removed sentences 0.996, whole review 1.000. The kept facts still carry more than the request does. Part is medicine and part is the reviewer choosing what to mention. Every agreement figure here is an upper limit.

**Cut, read by hand.** 50 records: none states the conclusion, 4 carry some reviewer framing.

## What this cannot tell you

- Only disputed denials appear. Nothing is learned about requests that were never denied.
- Agreement with past experts is not the same as being right.
- Later reviews that record facts were approved more often than those that do not. An intake record does not have that bias; the public file does.
- New York rows have no dates, so they are split at random and drift is not checked.
- The hand checks were done by the build agent, not by a clinician.
