# Claims and what backs them

Computed numbers. `test_the_numbers_the_readme_promises` fails when one of them changes.

- "**Move everything now** would lose 1,863,122 user-minutes, against 595,440 for repairing in place and 358,788 for the plan." | src/holdesk/plan.py:169 | Worked out by hand. Move everything: VPN 817,800 + broker 342,225 + gateway 693,513.6 + portal 9,583.3. Repair in place: 338,400 + 193,050 + 30,240 + 33,750. Plan: 263,306.7 + 50,407.5 + 30,240 + 14,833.3. Then the test above.
- "After 10 minutes 480 users are in, where 2,400 were expected." | src/holdesk/reading.py:10 | By hand: (10 - 2 minutes of DNS) x 300 sign-ins a minute. Then the test above and the button in a browser.
- "The clock moves to 09:39, and the VPN now stays: at the measured sign-in rate the best move saves 6%, below the 10% bar." | src/holdesk/reading.py:61 | The test above, and the button in a browser at 1360 and 390 px.
- "With its certificate done, only the broker is still worth moving." | src/holdesk/plan.py:70 | The test above, and the field in a browser. Without the certificate fix the broker stays too, because the move saves 4%.

Rules.

- "Fixes are shared among the engineers on the bridge, and the planner compares the possible service orders." | src/holdesk/plan.py:110 | tests/test_plan.py: a separate search on 25 random incidents, and a check that no engineer has two fixes at once. That check found a fault in the names, which is corrected.
- "If the primary blocks attacks and the standby does not, the service waits for the fix, or for a named person to accept the risk for at least the length of the repair." | src/holdesk/checks.py:336 | tests/test_checks.py: policy watching, missing, unreadable, and an exception that is too short.
- "Configurations are handled in memory and not stored by the server." | src/holdesk/main.py:91 | Read all of src/holdesk: the only files opened are the two sample configurations and the built page.
- "The app connects to no device and no ticket system." | src/holdesk/main.py:1 | Read all imports: there is no network client in the server.
