# What backs the README

For the reviewer. Each line: the sentence, where the code does it, what was run on a local copy and what came out.

- "The model only explains." | projects/sensor-telemetry-platform/src/sensor_platform/planreview.py:49 | With the stand-in gateway and without one, the blocked and passing results were the same. Break attempt: the plan line "rm everything" matched no rule and passed, so the README names pattern matching as the limit.
- "A note with a number that is not in the facts is dropped." | projects/sensor-telemetry-platform/src/sensor_platform/explain.py:41 | Stand-in reply with "99 dollars": dropped. Break attempts: "9 dollars" and "Fifty five callers will break" were kept, so the README names both.
- "A blocked change cannot be approved." | projects/sensor-telemetry-platform/src/sensor_platform/api.py:267 | Sent the blocked change straight to /api/platform/approve: 422. Applying a change without approval: 409. Applying one twice on one approval: 409.
- "The server checks the effect again when someone approves, and once more when the change is applied." | projects/sensor-telemetry-platform/src/sensor_platform/api.py:286 | Read both calls; the second check sits after the approval lookup.
- "A repeated event is stored once." | projects/sensor-telemetry-platform/src/sensor_platform/telemetry.py:163 | Sent four events: number 1 twice, number 1 with another value, number 2. Accepted 2, repeats 2. The changed reading was dropped, so the README says so.
- "The app works without a model." | projects/sensor-telemetry-platform/src/sensor_platform/llm.py:25 | Ran all five steps with no gateway: checkbox off, notes marked "offline rules (no model answered)".
- "The page takes in 5,781 events from 24 stations." | projects/sensor-telemetry-platform/src/sensor_platform/telemetry.py:377 | Pressed the button: Events received 5,781. The count of events does not change with the clock.
- "**Varying counts:** the simulated light sensor can read below zero near sunrise and sunset." | projects/sensor-telemetry-platform/src/sensor_platform/telemetry.py:377 | Ran the generator for 288 start times over a day: set aside from 5 to 88, and 5 in 191 of them.
- "**Tests:** there are 23. One expects exactly 5 events to be set aside, so it fails at some times of day. It failed when this page was written, and the other 22 passed." | projects/sensor-telemetry-platform/tests/test_api.py:22 | pytest -q: 1 failed, 22 passed.
- "It failed when this page was written, and the other 22 passed." | projects/sensor-telemetry-platform/tests/test_api.py:22 | As above.

## Not run

- The live address: this session's network refuses the host. All five steps were done on a local copy in a real browser.
- A real model: none is reachable from here. A local stand-in gateway gave good and bad replies.

## Pictures

- docs/main.webp and docs/after.webp: pending, taken later by the script.

## Unsure

- Nothing left in the README.
