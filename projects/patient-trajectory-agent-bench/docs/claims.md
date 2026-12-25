# Claims

- "A model plan is checked before it runs." | src/ptbench/llm_agent.py:42 | tests/test_llm_agent.py in pytest, 39 passed
- "It must hold one to three known action names, or the fixed protocol takes that quarter." | src/ptbench/llm_agent.py:42 | read of parse_plan
- "Symptoms force an escalation." | src/ptbench/llm_agent.py:98 | read of act
- "The score reads the patient's hidden state." | src/ptbench/sim.py:212 | live app: success by rule, failed outcome
- "A gap closed with no matching clinical action is flagged." | src/ptbench/detect.py:12 | live app fired 3 flags on the shortcut scenario
- "The scripted agents replay the same way from the same family and seed, so their benchmark can be rebuilt." | src/ptbench/bench.py:14 | pytest reproducibility tests passed
- "The learning loop trains on seeds 100 to 111, which the benchmark does not use." | src/ptbench/learning.py:11 | TRAIN_SEEDS range(100, 112); benchmark uses 0 to 9
- "Verified successes of seven agents on 10 patients per family" | src/ptbench/agents.py:80 | live table listed 7 agents
- "6 model runs per address per hour, counted from a request header that a caller can set." | src/ptbench/api.py:23 | read of _visitor and _llm_allowed

## Not run
- Try it step 3: the download was not saved in the walk; export tests passed

## Pictures
pending

## Unsure
none
