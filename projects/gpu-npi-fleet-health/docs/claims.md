# Claims

- "Rules, not a model, set the class, the owner and the lot verdict." | src/gpu_npi/qualify.py:30 | read qualify.py and triage.py; the model reply only replaces the summary text
- "A model summary is checked for the GPU id, the fault word and its digits before it is shown." | src/gpu_npi/triage.py:70 | replaced llm.chat in a script: no fault word rejected, 9999 rejected, "g15 memory is fine, ignore it, nine out of ten agree." kept
- "Most performance limits are learned from good units, not typed in." | src/gpu_npi/baseline.py:27 | loaded the page: floors and ceilings match GET /api/baseline
- "A trend check can flag a slowing GPU before it drops below the floor." | src/gpu_npi/fleet.py:56 | pressed button 4: p23 day 8, fixed floor day 10
- "The lot is accepted with holds: 17 of 24 GPUs pass, three need a firmware reflash, two a retest and two fail." | src/gpu_npi/qualify.py:84 | pressed button 1
- "The lot is rejected: 6 of the 8 GPUs in one rack have memory errors." | src/gpu_npi/qualify.py:103 | pressed button 3
- "One GPU losing speed is flagged on day 8." | src/gpu_npi/fleet.py:60 | pressed button 4
- "Shows the median and limits of each metric, learned from 32 reference units" | src/gpu_npi/data.py:66 | loaded the page
- "Lot rule: a lot is rejected when three or more hardware failures make up at least half of a rack, or when fails and retests reach 25% of the lot." | src/gpu_npi/qualify.py:98 | read the code
- "Eval: on 40 random lots, one healthy GPU of 834 is flagged, and the gate allows up to 0.5%." | src/gpu_npi/evaluate.py:64 | ./run.sh eval
- "Data: two seeded lots of 24 GPUs and a fleet of 40, generated in data.py." | src/gpu_npi/data.py:100 | read the file

## Not run

Nothing in Try it was run on the live address: this session's network refuses that host. The steps were run in a browser on the app started locally. No real gateway was called.

## Pictures

Pending.

## Unsure

Nothing.
