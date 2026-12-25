# Claims

- "The verdict comes from the probe results for the question's controls." | src/srd/questionnaire.py:40 | clean system: all eight Yes; all nine weaknesses: all eight No
- "Code refuses some wording, such as the word certified." | src/srd/questionnaire.py:85 | problems() on "CC9.9", "99 percent", "SOC 2 certified" and "fully isolated": each rejected
- "Other false claims can pass, so read the text against the verdict." | src/srd/questionnaire.py:29 | problems() passed "A customer can never see another customer's data." on a No
- "A typed question with no matching keyword gets no drafted answer." | src/srd/api.py:65 | live: bug bounty question escalated
- "Impact is set per weakness and likelihood from the probe's result or a set value." | src/srd/risk.py:64 | read register
- "Nine weaknesses you can switch on or off" | src/srd/probes.py:21 | live: nine boxes
- "Which of the 13 criteria have a finding against them" | src/srd/risk.py:4 | live: 0 of 13
- "Eight set questions, or your own" | src/srd/questionnaire.py:8 | live: Q1 to Q8
- "Readiness shows 0 of 13, and the risk register lists what each probe saw." | src/srd/review.py:13 | live run with nine ticked
- "Eight weaknesses are unticked and the score becomes 11 of 13." | src/srd/risk.py:4 | live: 11 of 13 after the fixes, one finding left
- "Findings ranked by impact times likelihood, each with a fix and a time" | src/srd/risk.py:64 | live register
- "each weakness alone on three seeds" | src/srd/evalrun.py:1 | live eval table: 3/3 per weakness

## Not run

- none: pip install, pytest (46 passed) and uvicorn were run in a copy

## Pictures

pending
