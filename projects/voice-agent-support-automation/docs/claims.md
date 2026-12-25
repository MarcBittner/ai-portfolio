# Claims checked for the README

- "The model only words the reply." | src/voice_support/narrate.py:64 | live Draft reply returned a model draft labelled with its tier; valid() read
- "Two readings must agree." | src/voice_support/pipeline.py:30 | T-107 routed to a person; T-112 routed to a person at -42%
- "The replay is a set of rules, not a speech engine." | src/voice_support/data.py:18 | code read of SAMPLES and simulate.run
- "The classifier matches 30 of 31 hand-labelled tickets against 26 for the keyword router." | src/voice_support/evaluate.py:27 | evaluate.run(): 0.968 and 0.839 of 31
- "Causes both readings agree on, seen three or more times across at least two accounts" | src/voice_support/measure.py:1 | recurring() rule text and result
- "31 tickets from 12 accounts. The queue marks 17 as automatic and 14 for a person." | src/voice_support/data.py:1 | Counter of routes: auto 17, human 14
- "usage has not fallen 30% or more" | src/voice_support/pipeline.py:19 | health() read
- "The first ticket, T-101, is already open." | src/voice_support/static/index.html:74 | live page on load

## Not run
- Dockerfile build: not run (no image builds in this batch).

## Pictures
- Pending: added later by script.
