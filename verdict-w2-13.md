BACK 6

Four of ten projects have no false line. A browser was used (the Chromium in /opt/pw-browsers), on copies I ran here from commit `cb549c09`. The live addresses are refused from this session, so "Try it not walked" on the live app applies to all ten.

| Project | False lines | Vague lines | Try it, live address | Try it, local run | Check |
|---|---|---|---|---|---|
| alert-triage-response-agent | 0 | 1 | not walked | ok | ok |
| analytics-platform-enablement-desk | 1 | 1 | not walked | ok | ok |
| bill-deadline-slo-desk | 1 | 0 | not walked | ok | ok |
| cat-exposure-warehouse | 1 | 1 | not walked | ok | ok |
| city-feed-quality-desk | 0 | 1 | not walked | ok | ok |
| finops-action-lake-desk | 1 | 2 | not walked | ok | ok |
| identity-abuse-decision-desk | 1 | 0 | not walked | fails at step 3 | ok |
| lakehouse-model-promotion-desk | 0 | 1 | not walked | ok | ok |
| reparable-asset-rice | 1 | 2 | not walked | ok | ok |
| road-condition-model-gate | 0 | 0 | not walked | ok | ok |

"Check ok" means `check.py --no-net --pictures-pending`. Without `--pictures-pending`, all ten fail for the same reason: `docs/main.webp` and `docs/after.webp` are not on the branch. The pictures and the live addresses were not checked.

## False

- `projects/identity-abuse-decision-desk/README.md:25` | FALSE | "A report made with hindsight says 55.4% of the fraud is caught. The same model, seeing only what was known at the time, catches 12.2%." | Step 2 leaves the cost at 20, and the page then shows 49.9% and 8.1%. The two printed figures appear only at the starting cost of 0.5, because the cost also sets the block line for this table (`src/abusedesk/models.py:159-172`, called from `src/abusedesk/static/index.html:99`). Fix: tell the reader to put the cost back to 0.5, or swap steps 2 and 3.
- `projects/reparable-asset-rice/README.md:29` | FALSE | "to read the database rule that refused the skipped step" | The page's refusal came from its SQLite copy of the rule (`src/rar/local.py:9-16`). The button shows the Oracle trigger (`db/03_extension.sql`), which did not run. Fix: "to read the Oracle version of the rule that refused the skipped step".
- `projects/cat-exposure-warehouse/README.md:39` | FALSE | "Each run, with the checks passed and whether it was published" | Only the last 12 runs are kept (`src/catwarehouse/pipeline.py:108`). After 14 loads, runs 1 and 2 were gone. Fix: "The last 12 runs, with ...".
- `projects/bill-deadline-slo-desk/README.md:44` | FALSE | "so anyone can pick any name on the team" | The list leaves out the overloaded engineer (`src/billdesk/static/index.html:80`). It offered Tomas, Dana, Kofi and Mei, not Priya. Fix: "so anyone can pick any name in the list".
- `projects/analytics-platform-enablement-desk/README.md:87` | FALSE | "a rise of 25% or more between October and November is marked as a spike" | Unattributed cost rose 61% and is marked "needs an owner" instead (`src/enablement/core.py:97-98`, and on the page). Fix: add "for a team; cost without an owner is marked as needing one".
- `projects/finops-action-lake-desk/README.md:43` | FALSE | "Budgets, forecasts, spike sizes and savings come from `engine.py`" | The captured saving is worked out in the page, which sends 85% of the estimate (`src/spend/static/index.html:64`, `est*0.85`). `engine.py:151` only adds up what was sent. Fix: say that the demo records 85% of the estimate as captured, so the $8,330 in step 3 is not a measured saving.

## Vague

- `projects/alert-triage-response-agent/README.md:42` | VAGUE | "The lookup drops log fields that hold a note to an AI" | True for the event that raised the alert (`agent.py:87`). The demo's planted note sits on event cl-02 (`world.py:63`), which that lookup never reads. It stays out because related events are passed on with only time, action and target (`agent.py:60`). So the stated limit, "A note in other words would reach the model", also holds only for the event that raised the alert: a reworded note on cl-02 did not reach the model, and one on id-20 did.
- `projects/city-feed-quality-desk/README.md:44` | VAGUE | "We sent kPa values under the old name `psi`, and they were loaded." | They reached the raw table, but 7 of 10 rows were then set aside as outside 0 to 200 psi (`checked_pressure.sql`). Three got through, and Westfield showed 189.6 psi. Say that some got through.
- `projects/lakehouse-model-promotion-desk/README.md:48` | VAGUE | "It is the share of late parcels among the riskiest 20%" | It can be read as how many of the called parcels are late. The code divides the late parcels in the riskiest 20% by all late parcels (`desk.py:48-51`). Say "the share of all late parcels that fall in the riskiest 20%".
- `projects/finops-action-lake-desk/README.md:26` | VAGUE | "replace the text with `+ sku=cpu-general-hour quantity=` and a 1" | Hard to follow. Print the whole line, `+ sku=cpu-general-hour quantity=1`, which passes.
- `projects/finops-action-lake-desk/README.md:58` | VAGUE | "A --> D[devflow.py] --> E" | `devflow.py` also calls the model gateway itself (`llm.chat` in `review`), and the diagram has no arrow for that.
- `projects/reparable-asset-rice/README.md:36` | VAGUE | "latest first" | It can be read as newest first. The order is most days late first (`local.py:107`).
- `projects/reparable-asset-rice/README.md:48` | VAGUE | "because the demo host does not run Oracle" | The code cannot show this, and the writer lists it as unsure.
- `projects/analytics-platform-enablement-desk/README.md:36` | VAGUE | "Matches each failed job to a runbook" | INC-504 has no matching runbook, and the page says so.
- `projects/cat-exposure-warehouse/README.md:16` | VAGUE | "not hosted yet" | There is no live address, which the standard asks for. I could not confirm the hosting state.

## What was run

- **Tests:** all ten suites pass. In `reparable-asset-rice` one test was skipped because it needs Oracle, so the Oracle claims were read in the code, not run.
- **Run it:** install and start worked for all ten on Python 3.13. No Docker image was built, and no real language model was used.
- **Scope:** the six batch commits change only `README.md` and `docs/claims.md` in these ten projects.

## What the check should have caught

- **A number that depends on an earlier step (identity).** Its `docs/claims.md` says "at the default cost", but step 2 changes the cost. Flag "default" in the claims line of a Try it number when an earlier step changes a setting, or replay the steps in order.
- **"Each run" over a shortened list (cat-exposure).** Flag "each", "every" and "all" in table rows when the code cuts the list, as in `[-12:]`.
- **Absolute words outside bold claims (bill-deadline, analytics).** Apply the rule to the limit sentences and to Technical details as well: "any name", "a rise of 25% or more".
- **A figure credited to the wrong file (finops).** When a line says that numbers come from a server file, search the page script for arithmetic on the same field.
- **Shown code that is not the code that ran (reparable-asset).** Flag text that says a displayed SQL file did something when the page uses another engine.

Minutes spent: 10.
