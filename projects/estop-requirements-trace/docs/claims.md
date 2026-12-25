# Claims and where they come from

- "A requirement is verified only when its linked tests pass." | src/reqtrace/analysis.py:46 | matrix() gave 7 verified of 10 and three with no test
- "The status is worked out from a test run, not typed in." | src/reqtrace/analysis.py:55 | read matrix(): it runs the cases on each call
- "Limit: the tests drive a software receiver, and the 100 ms output test reads a set delay of 30 ms instead of measuring one." | src/reqtrace/cases.py:30 | read press(): it compares processing_ms with 100
- "A change is tried on the changed design." | src/reqtrace/analysis.py:86 | impact with heartbeat 250 broke TC-02
- "The same test cases run with your settings on the software receiver." | src/reqtrace/analysis.py:86 | TC-02 reported stopped 1030 ms after the last frame
- "Limit: the page changes five settings only, and a change that passes is not shown to be safe." | src/reqtrace/api.py:13 | read Change: five fields
- "A battery warning level of 20 percent passes too." | src/reqtrace/cases.py:73 | impact with low_battery_pct 20 broke no test
- "The simulated receiver starts stopped and holds a stop." | src/reqtrace/receiver.py:42 | TC-03 passed; read receive(): only a reset clears stopped
- "Only an accepted reset frame starts it, and a reset is ignored while the button is held." | src/reqtrace/receiver.py:76 | sent stop then reset: still stopped
- "Frames with a wrong code or an old sequence number are rejected." | src/reqtrace/receiver.py:61 | TC-05 and TC-06 passed; a reset carrying another frame's code returned False
- "Limit: these rules use a demo key written in the code, and two of them can be switched off in the impact analysis." | src/reqtrace/receiver.py:29 | unticking verify_mac failed TC-05, unticking reset_needs_release failed TC-04
- "The draft check is plain rules." | src/reqtrace/analysis.py:14 | read lint()
- "The same sentence gets the same findings." | src/reqtrace/analysis.py:14 | read lint(): no randomness or outside call
- "Limit: it uses word lists, so "The machine shall halt when bad" gets no finding." | src/reqtrace/analysis.py:10 | lint() returned an empty list
- "Ten requirements with type, domains, test and status, wording problems under the text, and a CSV download" | src/reqtrace/baseline.py:19 | counted 10 in Chromium, fetched /api/matrix.csv
- "Compares 20 heartbeat and missed-frame settings by stop time, false stops per hour and radio frames" | src/reqtrace/analysis.py:105 | trade_study returned 20 options
- "Three findings appear: no "shall", the word "fast" has no pass or fail line, and no measurable limit." | src/reqtrace/analysis.py:14 | pressed Check in Chromium
- "The worst-case stop after link loss goes from 430 to 1030 ms, and test TC-02 fails." | src/reqtrace/analysis.py:100 | pressed Analyse change in Chromium
- "It recommends a 50 ms heartbeat with a stop after 6 missed frames, above a table of the options." | src/reqtrace/analysis.py:112 | pressed Compare options in Chromium
- "The page says 7 of 10 requirements are verified by a passing test, and that the remote control feature has no unhappy, safety or security requirement." | src/reqtrace/analysis.py:61 | loaded the page in Chromium
- "With the 30 ms delay, the worst case is 430 ms against a limit of 500." | src/reqtrace/receiver.py:27 | impact() reported 430 before
- "The app keeps nothing you type: each request is worked out and returned." | src/reqtrace/api.py:39 | read api.py: no storage and no cookie
- "Numbers outside these ranges are refused and the page asks you to check them." | src/reqtrace/api.py:14 | heartbeat 5000 showed "Check the values: 422"

- "The link loss test stops counting after 10 seconds." | src/reqtrace/cases.py:33 | read the loop: 10_000 ms

## Not run

- The Try it steps on the live address: this session's network refuses that host. All four were run in Chromium against a local server.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later.

## Unsure

- None.
