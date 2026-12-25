# Claims checked for bom-carbon-footprint-agent

- "Plain code computes the footprint." | src/bomcarbon/calc.py:7 | tests passed
- "The limit: an estimated weight counts in the total, and a line with no weight is left out." | src/bomcarbon/calc.py:14 | live demo: total rose after the estimates
- "Some claim requests are refused by pattern." | src/bomcarbon/guard.py:28 | live demo step 5
- "The limit: "Is it carbon free?" does not match." | src/bomcarbon/guard.py:7 | check() returned None
- "52 lines written with the rules score 1.0." | src/bomcarbon/evaluate.py:60 | run(): 52 lines, 1.0
- "On 16 other lines accuracy is 0.5625, and the misses are flagged for review." | src/bomcarbon/evaluate.py:60 | run(): 16 lines, 0.5625, 0 confident wrong
- "The question box does not call it." | src/bomcarbon/api.py:87 | read /api/ask
- "code asks for each missing weight up to two times." | src/bomcarbon/agent.py:9 | live demo step 2
- "A model pick must come from that line's options." | src/bomcarbon/pipeline.py:103 | read; tests passed
- "The limit: a line with no keyword match is offered the whole factor table, and a reply can also change a line that was not sent." | src/bomcarbon/pipeline.py:25 | second reader reproduced with a stand-in model
- "changing an entry's time, action or detail without redoing its hash breaks the chain." | src/bomcarbon/store.py:70 | read audit()

## Not run

- The free model option was not run. The Try it steps were run on the live demo.

## Pictures

Pending: docs/main.webp and docs/after.webp are to be added by the picture script.

## Unsure

- Nothing kept.
