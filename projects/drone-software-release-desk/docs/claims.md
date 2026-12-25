# Claims

- "The server decides who gets an update order." | src/main/java/dev/desk/RolloutService.java:55 | started rollouts over the API and on the screen: only aircraft without hold reasons got an order
- "It checks flight, motors, battery, radio link, hardware and time since last telemetry when it makes the order." | src/main/java/dev/desk/Preflight.java:16 | reset sample: KT-05, KT-06, KT-03, KT-08, KT-11 held with those reasons; PreflightTest covers hardware
- "The limit: an open order is not withdrawn just because the aircraft then takes off." | src/main/java/dev/desk/RolloutService.java:103 | posted flying telemetry for KT-01 after its order: order still SENT, passing result answered 200
- "A failed pipeline stage blocks a rollout." | src/main/java/dev/desk/RolloutService.java:48 | POST /api/rollouts 2.5.0: 409
- "A release carries three results: unit tests, simulated flight and bench test." | src/main/java/dev/desk/Model.java:21 | read the record and the screen
- "The server believes what was published, and publishing needs no sign-in." | src/main/java/dev/desk/Api.java:47 | published 2.5.1 with all checks true and no credentials: 201
- "A few aircraft go first." | src/main/java/dev/desk/RolloutService.java:54 | 2.4.1 canary went to KT-01 and KT-04
- "The canary takes one ready aircraft of each hardware type." | src/main/java/dev/desk/RolloutService.java:57 | same
- "A type with none ready gets no canary. Once ready, its aircraft can receive the update at the second step if the release is built for that type." | src/main/java/dev/desk/RolloutService.java:79 | armed KT-04 and KT-10, started, reported, cleared KT-04, advanced: KT-04 got a fleet order
- "A failed self-test on an open order halts the rollout." | src/main/java/dev/desk/RolloutService.java:106 | 2.4.0: rollout halted
- "After that, sending to the rest is refused." | src/main/java/dev/desk/RolloutService.java:68 | read the state check in advance; Try it step 3: the button is disabled on the halted rollout
- "The 12 latest events" | src/main/java/dev/desk/Store.java:106 | read the query
- "Six aircraft are on 2.4.1." | src/main/java/dev/desk/SampleFleet.java:30 | Try it step 5 in Chromium: 6 on 2.4.1
- "Five stay held, each with its reason." | src/main/java/dev/desk/SampleFleet.java:30 | Try it step 5 in Chromium: 5 held
- "Silence is staged: each time the state is read, or a rollout is started or sent on, the server marks all aircraft except KT-11 as just heard." | src/main/java/dev/desk/Store.java:54 | read heartbeat and its callers in Api.java
- "A rollout is marked complete only when an update result arrives and no compatible aircraft is left to update." | src/main/java/dev/desk/RolloutService.java:146 | read finishIfDone and its one caller; second start while running: 409
- "A report with a note over 200 characters is rejected, failure included." | src/main/java/dev/desk/Model.java:41 | second reader posted a failed result with a 201-character detail: 400, rollout not halted

## Not run

- The live address was not reached: the network refuses it. The Try it steps were done in Chromium on a local copy.
- The Kubernetes manifest was not applied.
- The Docker commands were run on a scratch copy with this network's proxy certificate and package mirror added; the app answered on /health.

## Pictures

Pending.

## Unsure

Nothing.
