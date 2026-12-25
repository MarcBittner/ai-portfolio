# Claims

- "The model does not compute the numbers." | src/forecast/api.py:66 | stubbed reply "Sales will hit 1000000." was carried in summary; forecast stayed [5,6,7,8,9]
- "That text is not checked, so it can state a wrong number." | src/forecast/llm_summary.py:40 | same stubbed reply returned unchanged
- "With method on auto and at least three values, each candidate forecasts held-back points at the end: a third of the series rounded down, at most eight." | src/forecast/forecast.py:44 | read; [1,5] returned naive with no backtest
- "The lowest average error wins, and a tie after rounding goes to the earlier candidate." | src/forecast/forecast.py:86 | second reader: tiny values tied and naive won
- "On auto, the holdout error shown is the score that chose the method, so it flatters." | src/forecast/forecast.py:84 | read: _select and the returned backtest call the same _backtest
- "On each side of the forecast it is 1.96 times the spread of the gaps between your series and the method's fitted values." | src/forecast/forecast.py:110 | horizon 30: width 1.0092 at step 1 and 1.0091 at step 30 (rounding)
- "By default, a point is marked when it is three or more standard deviations from the points before it, up to eight of them." | src/forecast/anomaly.py:17 | spike sample flagged index 6; [1,2,50] flags 50
- "A flat stretch blinds the rule: after eight equal whole numbers, even a large jump is not marked." | src/forecast/anomaly.py:22 | eight 5s then 99 returned an empty list
- "When each provider the server tries cannot connect, times out or returns an HTTP error, a template writes the summary." | src/forecast/llm.py:270 | no keys showed "via mock"; stubbed HTTP 500 returned the template
- "Some malformed replies, such as an empty content list, are not handled and the request fails." | src/forecast/llm.py:175 | stubbed Anthropic reply {"content": []} gave status 500
- "54 pass; 9 that need a running server are skipped." | tests/test_live_smoke.py:1 | ./run.sh test: 54 passed, 9 skipped
- "The app picks Holt-Winters with a season of four, so the forecast repeats the peaks." | src/forecast/methods.py:80 | pressed Seasonal pattern: method holt_winters, season 4

## Not run

- Step 4 CSV button: the file picker was not driven; parseCsv was read.
- Live address: refused by this session's network.
- ./run.sh demo, setup, test and serve were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
