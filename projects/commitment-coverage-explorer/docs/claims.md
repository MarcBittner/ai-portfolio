# Claims

Run on a local copy with `uvicorn cce.api:app`, a stand-in model gateway on a local port, and a headless browser.

- "Python works out the figures, not the model." | src/cce/domain.py:83 | read `overview` and `recommend`; `GET /api/overview` returned all figures with no gateway set
- "A draft's amounts are compared with the card's." | src/cce/explain.py:56 | stand-in replied with "$999,999"; built-in sentence shown and `rejected` held the draft
- "Spaces, stray commas or words such as "million" can get a wrong amount past it." | src/cce/explain.py:10 | read the `NUM` pattern; a second reader saw `$ 999,999` and `$26 million` accepted
- "A card shows its own working." | src/cce/static/index.html:80 | pressed Show math on the Coverage card; formula and inputs appeared
- "It explains without a model." | src/cce/explain.py:88 | no gateway and a non-JSON reply gave the built-in sentence; a reply of `[]` gave HTTP 500
- "The verdict follows a fixed rule." | src/cce/experiment.py:54 | opened tab 3, pressed Accept, read counts and verdict
- "It needs 100 views per group, a z score of 1.96 or more on acceptance, and no significant fall in downside checks." | src/cce/experiment.py:49 | read `results`
- "The counts start from invented history, and in experiment mode repeat clicks each count." | src/cce/experiment.py:29 | read `record`
- "A first-week batch job inflates the average." | src/cce/domain.py:39 | read `_seed`
- "A minus sign is not compared, and a `$` amount can match a percent with the same digits." | src/cce/explain.py:41 | read `_norm` and the `NUM` pattern at line 11
- "The recommendation tries levels in $0.50 steps and keeps the one with the highest net savings." | src/cce/domain.py:128 | `step: int = 50` is in cents; `GET /api/recommend?term=3y` returned $26.00 after 81 levels

## Not run

- Live address: this session's network does not allow it. All Try it steps were done on a local copy.
- Try it step 2 with a real model: no gateway was available; a stand-in was used.

## Pictures

Pending.

## Unsure

None.
