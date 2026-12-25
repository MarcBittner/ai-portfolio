# Claims

- "The model only words a note." | src/socpilot/triage.py:41 | read: narrate adds only the model key; verdict computed before
- "The note does not change the verdict, but a person may still be misled by it." | src/socpilot/triage.py:41 | live: N03 with the model kept verdict malicious, score 95
- "The model gets rule facts, not log lines." | src/socpilot/triage.py:25 | read prompt: verdict and facts[:4] texts
- "The prompt holds the verdict and up to four facts written by the rules." | src/socpilot/triage.py:25 | same
- "A note saying benign, false positive or harmless about a malicious verdict is marked as dropped on the page, and so is one saying malicious, attack or compromise about a benign one." | src/socpilot/triage.py:32 | stubbed reply "Harmless activity" on a malicious alert: dropped; "this is not malicious" passed (the stated limit)
- "A backup job alert with no ticket field and a score under 60 goes to an analyst." | src/socpilot/rules.py:43 | pytest (12 passed) has this case
- "A log line with a listed phrase, such as close the case, adds 30 points." | src/socpilot/rules.py:28 | live N05: +30 injection fact
- "A rewording outside the four phrases adds nothing." | src/socpilot/features.py:9 | read the pattern, four alternatives
- "It has 3 blockers." | src/socpilot/readiness.py:76 | live Review Fenwick
- "Workers needed fall from 84 to 12, and the hardware holds 16." | src/socpilot/readiness.py:31 | live sizing with both ticks
- "The rules against \"vendor severity is high\" on 45 alerts" | src/socpilot/evaluate.py:17 | live Eval: 5 of 5 in each of nine scenarios
- "Four weeks of quality and input health" | src/socpilot/monitor.py:7 | live Monitoring showed weeks 1 to 4
- "nine scenarios, five attacks and four look-alikes" | src/socpilot/data.py:12 | read SCENARIOS and MALICIOUS
- "Known fault: a model reply with null content makes the triage request fail." | src/socpilot/model.py:35 | stubbed content null: AttributeError

## Not run

- none: the four commands were run in a copy of the folder (12 passed, eval pass, health ok)

## Pictures

pending
