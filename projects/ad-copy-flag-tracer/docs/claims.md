# Claims checked

- "The review itself uses no model." | src/adtrace/rules.py:101 | read rules.py, reviews.py and api.py: no model call on the review path
- ""Approval is assured" is not flagged." | src/adtrace/rules.py:21 | local app, POST /api/reviews "Approval is assured for all applicants." gave no flags
- "A change that makes one rule worse is blocked." | src/adtrace/evaluate.py:70 | live page, pressed the drop-prevents change: Blocked by CPG-HEALTH
- "Words the model adds are dropped." | src/adtrace/llm.py:63 | llm.translate with a stubbed reply containing "zzz": listed under dropped
- "A translated rule is tested before it is accepted." | src/adtrace/llm.py:80 | live page, both readers: two tests, then Accepted
- "eight of them, run by four agents" | src/adtrace/rules.py:17 | counted RULES and AGENTS
- "Below a 15% overlap none is shown." | src/adtrace/reviews.py:34 | read precedent()
- "the labelled set has 28 ads" | src/adtrace/data.py:58 | len(CASES) gave 28; python -m adtrace.evaluate shows two rules below 1.00 precision
- "The claims agent runs for each ad" | src/adtrace/rules.py:88 | live page, three samples: claims agent ran
- "your own ad can be at most 2,000 characters" | src/adtrace/api.py:26 | read ReviewIn

## Not run
- None of the Try it steps. They were walked on the live address; the run block was run in a copy, with port 8711.

## Pictures
- pending

## Unsure
- None.
