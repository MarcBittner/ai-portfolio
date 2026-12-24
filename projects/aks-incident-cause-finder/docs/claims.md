# Claims checked
- "A cause is named only when its checks all pass." | src/cause_finder/analyze.py:242 | ran analyze() on the three incidents; read the single-supported rule
- "The analyzer is not told which fault was injected." | src/cause_finder/telemetry.py:5 | Window holds series and changes only; 200 seeds per incident gave the expected cause in all 600
- "Log volume has its own alert." | src/cause_finder/analyze.py:35 | log-bill incident: failed requests 3, no error alert, log alert at 14:32
- "The rules are plain code, not a language model." | src/cause_finder/analyze.py:1 | read the module; 14 tests passed
- "The cause is a bad deploy: the new version fails 17.9% of requests and the old one 0.04%." | src/cause_finder/analyze.py:154 | live demo and analyze()
- "log volume is 8.1x normal and one debug message is the increase" | src/cause_finder/analyze.py:102 | live demo
- "A table shows extra log data falling from 4.53 GB to 0, and a green line appears on the charts." | src/cause_finder/api.py:74 | live demo, Replay with the fix
- "**Alerts:** error budget burn above 14.4 over both 5 and 60 minutes against a 99.9% target, p95 latency over twice normal for 5 minutes, and log ingestion over twice normal over 15 minutes." | src/cause_finder/analyze.py:8 | literal
- "the right cause on 25 seeds for each incident" | tests/test_cause_finder.py:14 | 14 tests passed

## Not run
- Run it: pip install -e and uvicorn not run; tests ran with PYTHONPATH=src in a shared venv.

## Pictures
- Pending, added by script.

## Unsure
- None.
