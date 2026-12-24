# What backs the README

Each line: the sentence, where the code is, what was run.

- "The model reads, rules decide." | src/submission_agent/agent.py:72 | pytest (9 passed); browser walk of the four submissions
- "A value needs a line that states it." | src/submission_agent/agent.py:40 | passed a value with no quote and one its quote does not state: unsupported; a loss figure quoted from the revenue line passed, and an unquoted "demolition" class was declined, so both limits are stated
- "Documents are cleaned before the model sees them." | src/submission_agent/agent.py:102 | browser walk with Skylark; pytest; a name and a number with spaces stayed in, and a reworded order was not removed, so the limits are stated
- "Corrections become test cases." | src/submission_agent/evals.py:14 | browser walk: a saved revenue was scored in the next evaluation; a false correction was accepted, so the limit is stated
- "With your correction counted, the older prompt scores 91.7% against 95.8% for the live one." | src/submission_agent/evals.py:26 | browser walk after the correction in step 3

## Not run

- The live address: the network of the machine that wrote this refuses it. The steps were walked on a local server.
- The Anthropic API: no key was used. The browser walk and the scores come from the offline reader.

## Pictures

- docs/main.webp and docs/after.webp are pending. They come from a script later.

## Unsure

- Nothing open.
