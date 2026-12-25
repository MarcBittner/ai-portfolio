# Claims and where they come from

- "A proposal passes when it names the slow stage found in the data and sets exactly two of the three delivery measures, each at least 20 percent better than today, rounded to one decimal the stricter way, and no better than double the figure shown (or half, for time)." | src/t3review/metrics.py:72 | POST /api/teams/driver-safety/check with cycle 1 and PRs 100 was rejected as not believable; "lines" and "x" as targets were rejected; pytest 24 passed
- "Its limit: it does not judge whether the plan can work, and it accepts a different pair of measures from the one the page suggests." | src/t3review/metrics.py:83 | read verify(): it checks that the two names are in METRICS and never reads PAIR
- "It names a slow stage when a team has at least 20 pull requests and one stage after coding takes at least 1.2 times as long as the next." | src/t3review/metrics.py:40 | opened Fleet service: "No target proposed."; Check my targets there was rejected
- "Its limit: both thresholds are fixed numbers, not a statistical test." | src/t3review/metrics.py:11 | read the constants MIN_PRS and CLEAR_RATIO
- "It is the review wait beyond what a reviewer in the author's own zone would have caused." | src/t3review/seed.py:69 | driver safety page showed 12.7h a week lost; read timeline()
- "Its limit: working hours are weekdays 9 to 18 with December clock offsets and no holidays, and the replay assumes a second reviewer answers as fast as the first." | src/t3review/seed.py:69 | read timeline() and clock.py: the same latency is used for the rota zone
- "A browser cookie picks your list, kept in the server's memory, and nothing is sent anywhere else." | src/t3review/api.py:24 | pytest test_sessions_are_isolated_and_reset passed; read api.py, it makes no outgoing request
- "Reloading the app page or pressing Reset demo empties it, and it does not survive a server restart." | src/t3review/static/index.html:49 | adopted, pressed Reset demo, the list read "Nothing adopted yet."; boot() posts /api/reset on load
- "The first page shows 3 of 5 commitments on track." | src/t3review/seed.py:58 | loaded the page in Chromium: "3 of 5 commitments on track"
- "It holds at most 500 visitors and drops the oldest." | src/t3review/state.py:8 | read get()
- "All teams" | src/t3review/static/index.html:72 | the name of the back button and of the first screen; pressed it in Chromium and the team list returned

## Not run

- Nothing. Try it steps 1 to 5 were run in Chromium against a local server, and the Run it commands were run in a fresh virtual environment. There is no live demo to check.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later.

## Unsure

- None.
