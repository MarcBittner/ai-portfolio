# Claims

- "The worst situation counts, not only the average." | src/turnlab/turn_taking.py:130 | Evaluate baseline: worst_class_accuracy 0, BLOCKED
- "The gate needs at least 90% right in the weakest of the six, beside limits on cut-ins, false stops, missed interruptions and two delays." | src/turnlab/turn_taking.py:130 | read GATE: worst_class_accuracy 0.9
- "With twelve calls per situation, one wrong call moves that situation by about eight points." | src/turnlab/calls.py:93 | one in twelve is 8.3 percent
- "Wait longer only when a sentence looks unfinished." | src/turnlab/turn_taking.py:62 | mid-sentence pause: baseline cut in, tuned waited; test_tuned_ships_and_semantic_wait_is_the_cause
- "Ignoring "mm-hm" costs stopping time." | src/turnlab/turn_taking.py:29 | Evaluate eager: false_stop_rate 0.375; tuned p95_stop_ms 1020 against eager 600
- "Tuned needs 480 ms and does not, but its slowest stops (95th percentile) take 1,020 ms." | src/turnlab/turn_taking.py:28 | Evaluate tuned showed p95_stop_ms 1020
- "The same call gives the same result." | src/turnlab/calls.py:42 | test_deterministic passed
- "English labels only, one caller, no echo or mixed audio." | src/turnlab/calls.py:75 | read the call builder

## Not run

- Live address: refused by this session's network. Steps 1 to 5 were run in a local browser.

## Pictures

Pending.

## Unsure

None.
