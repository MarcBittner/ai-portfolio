# Claims

App: `uvicorn basdesk.api:app` on a local port, driven in Chromium. Extra cases with short Python scripts against the same code.

- "Old test results do not release a new setup." | src/basdesk/qualify.py:90, src/basdesk/store.py:57, tests/test_desk.py:37 | ran the tests, opened a change, pressed Release change: refused, five STALE; same after an earlier release
- "A change with a failed test is refused by the server." | src/basdesk/store.py:58, src/basdesk/api.py:104, tests/test_desk.py:28 | executed the tests and pressed Release change without the interlock: OQ-04 FAIL
- "Three of the four sample changes fail a test: higher gain, no door interlock and a wider alarm limit." | src/basdesk/store.py:10 | ran the protocols on the four: OQ-01, OQ-04 and OQ-03 fail in turn, the lower gain passes
- "The likely cause comes with its checks." | src/basdesk/diagnose.py:50, tests/test_desk.py:16 | ran the five faults on the approved settings: the right cause came first
- "With the higher-gain change open, it names the damper when the transmitter is at fault." | src/basdesk/diagnose.py:53 | ran the transmitter fault with the higher gain: damper and sensor both score 0.5, damper is listed first
- "An open door does not cause a false alarm." | src/basdesk/plant.py:124, src/basdesk/qualify.py:53 | OQ-04 passes with the interlock and fails without it
- "A door left open for 120 seconds raised no alarm in a trial, and the tests only cover 55 to 60 seconds." | src/basdesk/plant.py:124, src/basdesk/qualify.py:54 | simulated 30, 55, 60, 90 and 120 seconds: no alarm, pressure down to 3.68 Pa
- "The transmitter still reads 15 Pa, but the reference gauge reads 7 Pa." | src/basdesk/plant.py:103 | read on the page

## Not run

- The Try it steps on the live address: the network here refuses it. They were done on a local copy.
- The container image: not built. Local Python was 3.13, the container uses 3.11.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

Nothing left in the README.
