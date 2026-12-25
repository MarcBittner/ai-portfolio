# Claims, for the reviewer

- "A failed check blocks the release." | src/deploygate_hours/engine.py:88 | live app: D-102 and D-104 blocked
- "At 10 AM Pacific the sample practices are all open." | src/deploygate_hours/data.py:10 | live app: D-101 at 10 AM reached 55 (55) at the first step
- "Closed practices get the new version first." | src/deploygate_hours/engine.py:100 | live app: D-103 at 5 AM reached 55 practices, 0 open
- "It refuses agent, bot or AI as separate words." | src/deploygate_hours/engine.py:235 | live app: release-agent refused; tests/test_core.py

- "It is rolled back at the first step, with 55 open practices on it." | src/deploygate_hours/engine.py:125 | live app, D-103 at 10 AM: 55 practices, 55 open

## Not run

None of the Try it steps. All were done on the live address with a browser.
The install, tests and server were run on a copy of the folder.
The check ran with --no-net: github.com pages answer 403 from this session.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.
The older docs/screenshot.png is left in place and no longer linked.

## Unsure

Nothing kept that was not tried or read in the code.
