# The first two weeks on a client site

## Ask for
An export of past decisions: case id, kind of case, date, decision, the reason written, and **the intake record as it stood before the decision**. The intake record matters most. Reasons are written by someone who knows the outcome.

## The adapter file
Copy `adapters/dmhc.yaml`. The fields:

| Field | Meaning |
|---|---|
| `columns.case_id`, `year`, `decision`, `rationale` | Column names. `case_id: hash` if there is none |
| `columns.case_type` | One column or a list joined with " / ". Or `case_type_from_text` with a pattern and groups |
| `columns.attributes` | Known at intake. Never anything filled in after the decision |
| `approve_when` | `{equals: X}` or `{starts_with: X}` |
| `facts.cut` | `verdict_sentences` for medical review prose. Leave out when the facts column is a clean intake record |
| `split` | `train_years` and `test_years`, or `test_hash_share` when there are no dates |
| `target`, `strict` | Agree these with the client before anyone sees a result |
| `model_types` | Kinds that get model-written questions |

Files to read go in `files` with a checksum, or place them in the raw directory and list their names.

## Days
1. Get the export. Check that decisions and dates are what the client thinks they are (`leeway ingest`).
2. Agree the target floor and the split in writing.
3. `leeway build`: keyword rules, gate, map. Walk the map with the business owner.
4. Read 50 cut or intake records with the expert. Look for the answer hiding in the facts.
5. Write questions for the biggest kinds (`tools/build_labels.py`, on the client's approved model route).
6. Check 50 labels with the expert. Publish the agreement.
7. Ask the expert about look-alike cases decided differently.
8. Shadow run: the rule marks new cases, people still decide every one.
9. Compare on the fresh cases. Only then let a kind run alone, with weekly sampling. A kind marked "approve without review: no AI needed" is a separate choice for the business owner: it is a change to review policy, not a model going live.
10. Hand over `rules.lock`, the gate command for their pipeline and the runbook.
