# Claims

- "The model can raise a score and does not lower it." | src/mailverdict/reader.py:47 | fake "none" answer left the score unchanged (tests); live page raised 19 to 64 on the reworded message; check() accepted a quote of dots (the stated limit)
- "A new customer is flagged as low confidence." | src/mailverdict/engine.py:136 | the new organisation's message showed "low: new customer, little history"
- "The gate compares each kind of message." | src/mailverdict/replay.py:47 | candidate B blocked at threshold 60 for two kinds of good mail; it passed at 95; candidate A passed at 20 to 95
- "Results on the invented set at the default threshold: precision 91% and recall 79%." | src/mailverdict/replay.py:30 | live Replay tab showed 91% and 79%
- "Judging content alone gives recall of 27%." | src/mailverdict/replay.py:8 | replay mode content gave recall 0.274

## Not run

Every Try it step was run on the live address with a headless browser; the live model's answer varies. The commands under Run it were run from a copy of the folder with uvicorn on another port.

## Pictures

Pending.

## Unsure

Nothing kept.
