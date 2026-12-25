# Claims checked for README.md

- "The card says FAIL, with 2725 games killed and 1123 turned away." | src/gamefleet/sim.py:116 | pressed Run naive rollout in a browser on a local server: those numbers
- "It passes with no games killed, at a cost of 35829 server-minutes." | src/gamefleet/sim.py:234 | sim.run("viral", Policy()): pass, 0 killed, pod_minutes 35829
- "The simulator gives the verdict." | src/gamefleet/sim.py:239 | ran naive and default on all three patterns: naive failed, default passed
- "A run passes when, after the warm-up, no game is killed or turned away, at most about 1% wait a minute or more and the update finishes." | src/gamefleet/sim.py:239 | read of the fails list; naive steady failed on kills and 1.77% waits
- "Settings out of range are not run." | src/gamefleet/sim.py:44 | validate with target_util 2, an unknown key, NaN: rejected; pytest posts target_util 7 as a model reply and gets the code tuner
- "The limit: a setting the model leaves out takes the default, so `{}` is graded as the default under the model's name." | src/gamefleet/sim.py:45 | validate({}) returned the default policy with no error
- "Cited row ids are checked." | src/gamefleet/incidents.py:63 | verify() with [l1] [z9]: rejected
- "The limit: only one small letter and digits in their own brackets are read, and the words of the answer are not checked." | src/gamefleet/incidents.py:63 | verify() accepted "[L9] [l1]", "[l1] [zz9]" and "[l1, z9] [m1]"
- "A search in code gives a yardstick." | src/gamefleet/tune.py:19 | tune.best for all three patterns: 144 tried, a pass found

- "It tries 144 settings and keeps the cheapest that passes." | src/gamefleet/tune.py:19 | tune.best for all three patterns: tried was 144

## Not run

- The live address: this session's network refuses hosts of that kind, so the steps were run on a local server.
- Step 3 and 4 with a real model: no gateway here, so the page showed the code tuner and the code answer. The model path is covered by the tests with a stubbed reply.

## Pictures

pending

## Unsure

none
