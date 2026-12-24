# Claims

App: `python -m dealdesk` on a local port, driven in Chromium. Extra cases with short Python scripts against the same code.

- "A model's quote counts only if a buyer said it." | src/dealdesk/reader.py:55, tests/test_app.py:32 | stand-in model gateway returned an invented quote and a seller's sentence: both dropped
- "A real quote filed under the wrong heading was accepted in a trial." | src/dealdesk/reader.py:51 | the stand-in filed a buyer's licence sentence as champion: accepted
- "The scoring agent can write four score fields." | src/dealdesk/crm.py:6, src/dealdesk/crm.py:25 | pressed the button for Amount and called try-write for Stage, Amount, CloseDate and ForecastCategory: 403 for the four, each logged as write refused
- "If the model fails, the rules take over." | src/dealdesk/reader.py:84, tests/test_app.py:39 | a reply that is not JSON and an address that does not answer: the reader is shown as rules (model failed)
- "Limit: patterns match words, so "My budget is gone, so I approve nothing." still counts as proof of a buyer with budget." | src/dealdesk/reader.py:11, src/dealdesk/reader.py:42 | added the sentence as a buyer line: Economic buyer became confirmed
- "The last quarter is kept out of the tuning." | src/dealdesk/backtest.py:70, src/dealdesk/backtest.py:46, tests/test_app.py:89 | pressed Tune on earlier quarters; read the grid search, which skips Q4
- "Weights are chosen on three earlier quarters and judged on the fourth: with the starting weights, 20 of the 22 deals it called were won, against 15 of 30 that salespeople had promised." | src/dealdesk/backtest.py:62 | read from the Backtest screen and /api/backtest
- "Rep commit shows $1,940,000, the risk-adjusted value of the same deals is $945,712, and two Commit deals at risk are flagged." | src/dealdesk/app.py:88 | read after Reset sample data
- "Its score is 58, and Economic buyer is not confirmed." | src/dealdesk/scoring.py:74 | clicked the fourth row, OPP-1001: score 58, status missing
- "The score becomes 61 and the quote appears next to Economic buyer." | src/dealdesk/app.py:111 | pressed the button with the default text
- "The new weights rank the earlier quarters better, but the last quarter a little worse." | src/dealdesk/backtest.py:55 | earlier quarters 0.757 to 0.789, last quarter 0.896 to 0.875
- "Someone who rewrites the whole chain, or drops the last entry, is not detected." | src/dealdesk/crm.py:32 | did both in Python: verify still returned True; an edited entry returned False

## Not run

- The Try it steps on the live address: the network here refuses it. They were done on a local copy.
- The container image: not built. Local Python was 3.13, the container uses 3.11.
- A real model: tried only with a local stand-in for the gateway, not with a paid one.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

Nothing left in the README.
