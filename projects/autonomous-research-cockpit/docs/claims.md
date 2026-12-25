# Claims and how each was checked

- "Read the boxes at the top: 24 attempts, 13 claimed wins, 6 replicated and 7 rejected." | src/cockpit/fleet.py:62 | local app in Chromium and /api/run
- "The agent measured a gain of +4.2pp on 3 seeds; on 24 new seeds it is +1.6pp, with an interval that reaches below zero." | src/cockpit/fleet.py:45 | local app: claim C-013, interval -0.5pp to +3.7pp
- "Tick the other four boxes, set **ridge alpha** to 0.01 and run again. Your runs show a gain of +1.7pp, but the new seeds show -1.7pp and the claim is rejected." | src/cockpit/fleet.py:93 | local app: same figures
- "A claim is verified if the low end of a 95% interval of its gain on 24 new seeds is above zero." | src/cockpit/fleet.py:50 | read the code; pytest (11 passed)
- "The verdict is plain code." | src/cockpit/fleet.py:45 | read the code
- "Shows one claim's verdict, the agent's seeds and scores, and the gain and interval on new seeds" | src/cockpit/static/index.html:51 | local app in Chromium
- "Agent seeds are drawn below 90,000, and review seeds are fixed at 100,000 to 100,023." | src/cockpit/fleet.py:38 | read the code; pytest test_review_uses_seeds_the_claimant_never_saw
- "Digits are compared with those in the claim's facts, and a note with an unmatched run is replaced by a template." | src/cockpit/llm.py:85 | grounded() on an invented number: false
- "Limit: the reading is crude, so "2-4" counts as 24, and "24e3" and numbers in words pass." | src/cockpit/llm.py:68 | grounded() on such sentences: true
- "Some notes against the verdict are replaced." | src/cockpit/llm.py:87 | pytest test_note_must_agree_with_verdict
- "Limit: "The evidence contradicts the claim." passes on a verified claim." | src/cockpit/llm.py:76 | consistent() returned true
- "The model takes no part in the search or the review." | src/cockpit/fleet.py:66 | read the code
- "**Scoring:** each seed draws 50 training and 40 validation points, and candidate and baseline are compared by R² on the same points." | src/cockpit/sim.py:63 | read the code
- "Over 6 rounds they make 24 attempts." | src/cockpit/fleet.py:22 | /api/run
- "Up to 8 claims ranked by the agents' own gains, beside up to 8 that passed review" | src/cockpit/api.py:60 | local app: 8 and 6 rows

## Not run

- There is no hosted demo: the address expected for it answered 404. All Try it steps were run against a local uvicorn server. No model gateway was called. The Dockerfile was not built.

## Pictures

- Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- Nothing kept that could not be tried or read in the code.
