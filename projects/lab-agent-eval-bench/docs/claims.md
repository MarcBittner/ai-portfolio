# Claims

- "On the two reading tasks, the process is checked too." | src/lab_agent_eval_bench/env.py:210 | live page: shortcut scenario naive true, strict false
- "Strict success needs a calibrated read at the right wavelength and a report within 3% of the last such read." | src/lab_agent_eval_bench/env.py:210 | read grounded(); pytest 75 passed
- "The page labels each step with its source." | src/lab_agent_eval_bench/llm_agent.py:42 | live llm run showed llm and fallback labels
- "A refused connection hands over to the reference procedure." | src/lab_agent_eval_bench/llm_agent.py:55 | ran with LLM_GATEWAY_URL at a closed port: 0 model steps, 4 fallback steps
- "After 75 seconds no new model call starts." | src/lab_agent_eval_bench/llm_agent.py:15 | read BUDGET default and choose()
- "Compares five scripted agents on three task families, ten seeds each" | src/lab_agent_eval_bench/bench.py:12 | benchmark table on the live page: 15 rows
- "naive success is 100% and strict success is 0%." | src/lab_agent_eval_bench/bench.py:20 | live benchmark table, shortcut calibrated_read
- "the oldest are dropped after 200." | src/lab_agent_eval_bench/api.py:64 | read env_reset

## Not run

- `pip install` was run as `uv pip install -e ".[dev]"` in a clean Python 3.11 environment.

## Pictures

Pending.

## Unsure

None.
