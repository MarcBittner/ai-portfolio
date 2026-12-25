# Claims

- "It compares 61 records: parity 88.5%." | src/eecd/parity.py:69 | pressed the button in a local Chromium: 61, 88.5%
- "Four differences are faults in the new service, three in the old system, and one is only a time zone." | src/eecd/parity.py:72 | compare(): migration 4, legacy 3, benign 1
- "Of six waves, four are blocked, one is waiting and one needs sign-off." | src/eecd/plan.py:30 | opened Cutover plan locally: 4 blocked, 1 waiting, 1 signoff
- "The last cuts over in week 19." | src/eecd/plan.py:49 | same screen: week 19
- "The last cutover moves to week 22." | src/eecd/plan.py:31 | set Engineers to 2 locally: week 22
- "The model does not judge the records." | src/eecd/parity.py:67 | read compare() and api.py: the model is called only for the note
- "The labels have limits: some causes are inferred from a student's whole order history, and a missing sign-in link on an otherwise correct new record hides a wrong old one." | src/eecd/parity.py:30 | read classify(): the sign-in branch needs the new record to match; C1, C5, C6 read the student's orders
- "Four of the six waves are blocked while a cause on their fixed list is open." | src/eecd/plan.py:35 | plan with no open causes: all six ready; with the data: four blocked
- "This is a status on a plan: nothing is switched, and the rollback flag it names is only text." | src/eecd/plan.py:49 | searched src for a route flag: the string in plan.py only
- "A cutover does not land in the freeze." | src/eecd/plan.py:33 | windows 4-7, 8-12, 20-30: no cutover week inside
- "Waves run one after another, and engineers beyond four change nothing." | src/eecd/plan.py:31 | plan with 6 and with 20 engineers: week 19 both
- "A run of digits that is not in the facts rejects it, as does an unknown id like C7 or s03, and "block" must appear while a wave is blocked." | src/eecd/narrate.py:30 | verify() rejected 99, s13 and a text with no block word
- "A right number used wrongly passes, as do "19/4", "C61", numbers in words, people's names and "unblocked"." | src/eecd/narrate.py:34 | verify() passed "unblocked ... ninety ... Ana" and "4 engineers lost 3 records"; the second reader passed "1/4" and "C61"
- "Some other faults, such as a reply that is a web page or has a null answer, leave the request unanswered, and the page gives up after about four minutes." | src/eecd/static/index.html:121 | fake server: HTML and null content left the job pending; 120 polls of 2 s read in the page
- "Data: 61 compared records, from hand-written and generated orders." | src/eecd/parity.py:65 | compare() total 61
- "Eval: python -m eecd.evaluation runs 12 labelled cases, written alongside the rules." | src/eecd/evaluation.py:14 | ran it: gate true, n 12
- "Tests: 9 tests cover the rules, the verdicts, the plan, the draft check and the API." | tests/test_core.py:16 | pytest: 9 passed

## Not run

- The live address was not opened: this session's network refuses the host. The Try it steps were done on a local copy with no model server; step 5 with a model was run against a stand-in server through the API.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- None.
