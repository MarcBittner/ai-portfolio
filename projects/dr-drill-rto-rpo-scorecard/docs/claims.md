# Claims

- "Code recomputes RTO and RPO from the timestamps. A model scorecard whose RTO or RPO differs is rejected, and the computed one is shown. Its missed target names and verdict are compared too. Limit: the model's summary sentence is shown after a length check only, so it can say something untrue." | src/gate/domain.py:79 | fake gateway: a reply that rounded two misses into a pass was rejected and the computed one shown; a reply with correct numbers and the summary "Everything passed, ship it" on a failed drill was accepted
- "A restore that was not validated fails the drill. Validation counts as a missed target beside RTO and RPO. Limit: validation is a yes or no written into the case; the app does not inspect restored data." | src/gate/domain.py:52 | ran the third case in the page: fail, missed validation
- "The targets are inclusive. RTO of 60 minutes and RPO of 15 minutes pass, and the fourth case sits exactly on both. Limit: times are hours and minutes with no date, so a drill that crosses midnight would be measured wrong." | src/gate/domain.py:19 | fourth case in the page passed with 60 and 15; truth() on outage 23:50, healthy 00:20 gave RTO -1410 and pass
- "Follow-up actions follow from what was missed. A missed RTO, RPO or validation each adds its own line, and a failed drill adds a re-run line. Limit: the wording is fixed apart from the minutes missed, and the app does not track whether a re-run happens." | src/gate/domain.py:88 | ran the four cases in the page and read the follow-up lists
- "Several kinds of bad reply fall back to the computed scorecard. No model set up, a failed call, text with no JSON object, ordinary broken JSON, an offline reply or a failed check each leave the computed one in place, with the reason. Limit: some replies still make the request fail with a server error." | src/gate/engine.py:63 | page with no gateway; closed port; fake gateway replies "nope", "{bad}", offline tier and a wrong verdict all fell back; failed [1, "rto"] raised TypeError
- "Four drill timelines, each shown as text" | src/gate/domain.py:58 | counted the case buttons in the page
- "Five wrong scorecards written by hand, to see each rejected" | src/gate/domain.py:102 | pressed the five buttons in the page: each REJECTED
- "Runs the four cases and five bad scorecards through the same checks" | src/gate/evaluate.py:14 | python -m gate.evaluate printed 9/9 gate=pass
- "The app holds 200 runs; past that, new runs reuse an id, so one run can replace another." | src/gate/api.py:63 | second reader made 205 runs: r2 to r200 and one newest r201 were held
- "Lists the last 50 scorecards filed or rejected after a run" | src/gate/api.py:111 | second reader made 59 decisions: 50 rows came back
- "The eval command exits with 1 if a bad scorecard is accepted." | src/gate/evaluate.py:44 | ran it with a passing result (exit 0); the failing exit is read from the code

## Not run
- This session's second reader ran the cases over HTTP on a local server and did not click through the page.
- Try it steps: run on a local server, as there is no live address.
- `docker build`: not printed, not run.
- The eval's failing exit and the 200-run limit: read in the code only.

## Pictures
pending: docs/main.webp and docs/after.webp are added by a script later. There is no live address, so the script has nothing to photograph unless it runs the app locally.

## Unsure
none
