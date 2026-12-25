# Claims

- "A model is judged on the features it would have had." | src/attack_path_platform/model.py:64 | release gates: v3 replay 0.737, blocked
- "A broken range or stale feed holds the batch." | src/attack_path_platform/features.py:81 | Scanner upgrade and Collector stopped quarantined
- "A clearly worse candidate is marked rolled back." | src/attack_path_platform/serving.py:30 | Force a canary of v3: ROLLED BACK
- "Code checks the language model's answer." | src/attack_path_platform/ai.py:59 | stub gateway probes
- "More than 1% of values out of range, or more than 5% stale, quarantines it." | src/attack_path_platform/features.py:81 | read
- "A Brier score more than 0.02 worse than v1 fails it." | src/attack_path_platform/serving.py:11 | read
- "Version v3 scores 0.959 offline but 0.737 when replayed with the values known at the time, and is marked blocked." | src/attack_path_platform/model.py:58 | pressed Run the release gates
- "Press Run the release gates." | src/attack_path_platform/static/index.html:26 | pressed
- "Data: invented paths from fixed seeds; 500 are held back for replay." | src/attack_path_platform/platform.py:16 | canary shows 500 requests

## Not run

- The live address: this session's network refuses the host. Steps were run on a local server with a headless browser.
- No real language model: a stub gateway stood in.

## Pictures

pending

## Unsure

none
