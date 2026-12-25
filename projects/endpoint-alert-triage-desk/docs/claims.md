# Claims

- "Code sets the verdict." | src/eptriage/triage.py:68 | read score_alert and verdict; test_triage_never_reads_the_answer_key passed
- "A fixed table of signal weights scores each alert: signature, parent process, sensitive target, sign-in events and change tickets among them." | src/eptriage/triage.py:30 | read signals(); opened the top case on the live page
- "The model writes a note afterwards." | src/eptriage/triage.py:129 | pressed Explain on the live page
- "The table was written by the same author as the test data." | src/eptriage/static/index.html:158 | read the Eval tab note on the live page, which says generator and scorer share an author
- "A number check screens the note." | src/eptriage/triage.py:122 | pressed Simulate a wrong model note; template shown
- "It reads each run of digits, with any decimal part, and shows the template if one is not in the case facts." | src/eptriage/triage.py:124 | test_note_verifier_rejects_invented_numbers passed
- "A number spelled as a word passes, and so does a wrong claim that reuses a number from the facts." | src/eptriage/triage.py:23 | verify("Nine hundred hosts are compromised.") and verify with the score as a host count both passed
- "Containment waits for an approval." | src/eptriage/actions.py:57 | Apply without approval on the live page was refused
- "Apply is refused until the proposal is approved, and isolating needs a contain verdict." | src/eptriage/actions.py:26 | test_isolation_needs_contain_verdict_and_budget_holds passed
- "There is no sign-in, so whoever opens the page can approve." | src/eptriage/api.py:107 | approved on the live page without signing in
- "A rollout must list the canary ring first." | src/eptriage/policy.py:67 | rings ["early"] refused; Bad: no canary ring sample refused
- "The guard also refuses a block-mode rule on unsigned programs that hits over 20% of devices in scope." | src/eptriage/policy.py:84 | Bad: blocks too much sample refused on the live page
- "A ring with more than 10% broken halts the run." | src/eptriage/policy.py:97 | Downloads sample rolled back at early on the live page
- "A rule that only requires encryption or a current sensor counts no device as broken." | src/eptriage/policy.py:95 | rolled out the encryption sample: hits counted, broken 0, completed
- "The note claims a count that is not in the case, so the template text is shown instead." | src/eptriage/triage.py:135 | live page showed 92 hosts rejected
- "The canary ring passes, the early ring breaks 33% of its devices, and the rollout is rolled back." | src/eptriage/policy.py:97 | live page Roll out: early 4 of 12 broken
- "You see a short note, who worded it, and a three-line playbook." | src/eptriage/triage.py:15 | pressed Explain on the live page
- "Scores on six seeded fleets, with the scenario the scorer misses" | src/eptriage/evaluate.py:8 | opened the Eval tab
- "a score of 6 or more is contain, 3 to 5 investigate, 0 to 2 needs info, below 0 close." | src/eptriage/triage.py:14 | read VERDICT_BANDS
- "proposals are refused for close and needs info cases." | src/eptriage/actions.py:22 | proposed on a needs info case and a close case; both refused
- "Three devices can be isolated at once." | src/eptriage/store.py:13 | filled the isolated set with 3 and proposed again; refused
- "Eval: on fleets 1 to 6 the scorer escalates 36 of 42 attack cases and 0 of 132 benign ones." | src/eptriage/evaluate.py:16 | python -m eptriage.evaluate
- "The vendor-severity rule reaches the same recall and escalates 84 benign cases." | src/eptriage/evaluate.py:44 | python -m eptriage.evaluate: both recall 0.857
- "All six misses are a credential dump through a signed program, left as needs info." | src/eptriage/evaluate.py:16 | live Eval table: signed_lolbin_dump 6 cases, 0 escalated; other attack rows fully escalated
- "Data: the demo fleet uses seed 7: 48 laptops and 30 alerts in 29 cases." | src/eptriage/api.py:13 | read the live page overview line
- "A mistyped address, an oddly shaped reply or a policy with no name can cause a server error." | src/eptriage/model.py:40 | read the caught exceptions: IndexError and AttributeError are not among them
- "A narrow scope can leave the canary ring empty, and an empty ring passes." | src/eptriage/policy.py:96 | read rollout: empty ring has rate 0.0; canary holds only IT laptops

## Not run

- None of the Try it steps were skipped. They were done on the live page. The Run it commands were run in a copy of the folder; the server was checked with curl and then stopped.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- None.
