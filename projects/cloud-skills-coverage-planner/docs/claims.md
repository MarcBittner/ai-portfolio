# Claims

Run on a local copy, Python 3.11. pytest: 12 passed.

- "One certified person is still a risk." | src/cscp/engine.py:97 | pytest, test_uncovered_skill_scores_three_times_criticality and test_single_person_is_flagged_and_two_holders_is_covered
- "The plan is checked by the scoring rule." | src/cscp/engine.py:143 | 400 random platforms and teams: the second score was equal to that of the last step
- "Quick wins come first." | src/cscp/engine.py:126 | pytest, test_studying_a_cert_halves_the_effort; app: the first step is a started course, 42 to 30
- "In a test on random teams, some other sets did as well in fewer weeks." | src/cscp/engine.py:109 | 3,000 random one-person teams compared with all sets of certifications; one plan took 27 weeks where 23 were enough
- "A misspelled skill is refused, not skipped." | src/cscp/engine.py:44 | pytest, test_bad_input_is_refused; app with "nope" as a certification: "unknown certification 'nope'" and the person's name
- "Limit: two people with the same name are accepted and count as one person." | src/cscp/engine.py:48 | two people named A with the same certification: the request was accepted; holders are kept as a set of names
- "The risk is 42 now and 3 after the plan." | src/cscp/engine.py:139 | seen in the app
- "It takes the risk from 42 to 30." | src/cscp/engine.py:134 | seen in the app
- "The risk is now 60, and 9 after the plan." | src/cscp/engine.py:101 | seen in the app after the edit
- "Six findings are listed." | src/cscp/engine.py:70 | counted in the app
- "What it knows: 7 certifications and 21 skills." | src/cscp/engine.py:21 | counted from CERTS and SKILLS
- "The code picks the fewest certifications first and compares weeks only among sets of that size." | src/cscp/engine.py:153 | 3,000 random cases: 17 had a larger set with fewer weeks. The page calls this set "Fewest-weeks", which is not exact

## Not run

- The live address: this network refuses it. The Try it steps were done in a browser on a local copy.
- The container: no Docker daemon here.

## Pictures

- Pending: `docs/main.webp` (step 1) and `docs/after.webp` (step 3).

## Unsure

- Nothing left.
