# Claims

Each line quotes the README, names the code behind it, and says what was run against the app or its code.

- "**An alert needs a long and a short window to agree.** A three-minute spike of 5% errors does not wake anyone. The price is time: on the conversion API, with its 99.9% target, 5% errors raise the alert after 18 minutes, and a total outage after one. Other targets give other times." | src/desk/slo.py:60 | Fed firing() with minute series: 3 minutes at 5% errors gives no page. Counted the first paging minute: 18 at 5% errors, 1 at 100%.
- "**The release answer comes from the error budget.** A page alert or a spent budget gives "HOLD". A ticket alert, or under a quarter left, gives "CAUTION". The limits are the same for all five services and are set in code." | src/desk/slo.py:71 | Pressed HOLD, CAUTION and SHIP in the page and read each reason. Read api.py: no per-service setting.
- "**The alert file and the screen share one table.** The Prometheus rules in `deploy/slo-rules.yaml` are generated from the table the desk evaluates, and a test fails if they differ. The file has not been loaded into a running Prometheus." | src/desk/rules.py:17 | Ran `python -m desk.rules` and compared it with the committed file: identical. test_committed_prometheus_rules_match_the_policy passes. Never loaded into Prometheus.
- "**Your run is your own.** The page sends the actions you took with each request, and the server stores none. Two visitors do not change each other's run, but a reload starts yours again." | src/desk/scenario.py:23 | Took actions in the page, asked the server without actions: the opening state came back. Reloaded the page: 13:45 again.
- "The limits are the same for all five services and are set in code." | src/desk/slo.py:42 | Read RULES and gate(): one set of numbers.
- "Five services with their target, the budget left and a release answer" | src/desk/slo.py:24 | Counted five rows in the page.
- "For five services that makes 20 rules in the file." | src/desk/rules.py:19 | Counted 20 alerts in deploy/slo-rules.yaml.
- "Six pods then wanted 240, over a limit of 200, which is why more pods made it worse." | src/desk/scenario.py:79 | Read the page before any action: 240 of 200. After more pods: 480 of 200.
- "A burn rate of 1 spends exactly the whole budget in that time." | src/desk/slo.py:50 | test_burn_rate_of_one_spends_exactly_the_budget passes.
- "It exits with 0 to ship, 1 on "HOLD" and 2 if there is no answer. "CAUTION" also exits with 0." | src/desk/gate.py:26 | Ran the command: conversion-api 1, click-redirect 0, an unknown service 2. Read line 26 for "CAUTION".

## Not run

- The live address: this session's network refuses it. All five steps were done in Chromium against the app started locally with the printed commands (on another port).
- `deploy/slo-rules.yaml` in a real Prometheus: none is available here, and the README says so.
- `pytest -q`: 16 passed.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later by a script.

## Unsure

Nothing left in the README.
