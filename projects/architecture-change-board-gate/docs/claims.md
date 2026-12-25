# Claims

- "Code recomputes the combined availability." | src/gate/domain.py:47 | Run it on option A: series product 998300 ppm
- "Two standards can block a design." | src/gate/domain.py:56 | option A blocked c3 (one replica) and c4 (unencrypted)
- "A model's answer is compared with the code's." | src/gate/domain.py:76 | pytest; the five bad proposals were rejected
- "The page has its own answer to fall back on." | src/gate/engine.py:65 | no gateway set, API calls with use_model
- "Recording a decision is simulated." | src/gate/api.py:1 | pressed the button: approved (simulated, nothing external changed)
- "Four prepared designs, each a chain of parts with a target" | src/gate/domain.py:30 | page lists four cases
- "Five hand-made wrong answers, to see each one rejected" | src/gate/domain.py:96 | evaluate: five bad proposals rejected
- "On the two cases that block, if no gateway is set, the call fails, the gateway replies from its offline tier, or the text has no braces, you get the code's answer and a note saying why." | src/gate/engine.py:65 | read the handler; stub gateway probes
- "Under Bad proposals, press Takes the weakest part as the composite. It is rejected: it says 999000 parts per million where the code gets 998300." | src/gate/domain.py:99 | pressed it: REJECTED with those figures
- "Display: availability in the design text is shown to two decimals, so 99.995 reads as 100.00." | src/gate/domain.py:26 | page shows managed rules engine 999950 as 100.00%

## Not run

- No public address is listed for this project, so the Try it steps were run on a local server with a headless browser.
- No real model: a stub gateway stood in.

## Pictures

pending

## Unsure

none
