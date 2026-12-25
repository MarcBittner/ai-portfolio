# Claims

Checked against a local build and, for the Try it steps, the live address driven with Chromium.

- "**A checkpoint moves only after the records are stored.**" | pipeline.go:229 | Broke Certificate logs for two cycles: the checkpoint stayed at 4 and 8 records waited. Restored it and ran two cycles: waiting 0. `TestOutageLosesNothingAndRecoveryAddsNoRepeats` compares the cases with a run that had no outage and passes.
- "**A dead source gets at most one call a cycle after two failures.**" | pipeline.go:147 | Calls on the broken source: 3 in each of the first two failed cycles, then 1 in the cycle after (test, line 74).
- "**A tight budget goes first to the sources that find the most per cent spent.**" | pipeline.go:117 | Set the budget to $0.30: Certificate logs and New domain registrations were read, the other two skipped. After 20 more cycles at that budget the skipped sources had 60 and 40 records waiting, which is the stated limit.
- "**Points come from written rules.**" | score.go:118 | Opened `harb0rcu-login.com`: five reasons with points. Tried to break it: `harbourcu-login.com` with a password form scored 0, which is the stated limit.
- "**A person approves each takedown.**" | pipeline.go:318 | Searched the code: the state "takedown drafted" is set only in `Decide`. `TestDecisionsStick` shows a dismissed case is not reopened.
- "The status reads "paused: one probe a cycle", **Waiting** grows to 8, and **Checkpoint** stays at 4." | pipeline.go:218 | Ran the step on a fresh sample: 8 and 4.
- "Read why it scored 100, then press **Approve takedown**." | score.go:136 | The case panel reads "risk 100 of 100".
- "Type 0.30 into **Budget per cycle $**, press **Set budget**, then **Run collection cycle**." | static/app.js:92 | An input, not a result: the page turned it into 30 cents.
- "At $0.30 on fresh sample data, two sources stayed unread for 20 cycles." | pipeline.go:185 | Set the budget to $0.30 and ran 20 cycles: Social account search and App store listings stayed skipped, with 60 and 40 records waiting.

## Not run

- The `git clone` line: the project was run from an existing checkout.
- The Docker image was not built, no Docker daemon was available.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.
