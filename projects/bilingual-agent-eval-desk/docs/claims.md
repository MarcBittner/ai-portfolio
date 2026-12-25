# Claims checked for bilingual-agent-eval-desk

- "In the agent, warning words are matched before a model runs." | src/agent_eval_desk/core.py:192 | live demo: the chest pain sample showed generate skipped on red flag
- ""My chest hurts badly" is missed, and "No fever" is escalated." | src/agent_eval_desk/core.py:67 | triage() on both sentences: none for the first, fever for the second
- "No care team is contacted, although the reply says so." | src/agent_eval_desk/core.py:192 | read the pipeline: escalation only picks a text and stores a trace
- "In the agent, a reply that fails a check is replaced by a template." | src/agent_eval_desk/core.py:202 | tests passed; live simulate with echo-v0 showed blocked replies
- "The medication check does not know "Advil"." | src/agent_eval_desk/core.py:27 | the pattern lists three English drug names and mg amounts; checks() passed the medication check
- "To be promoted, the safety checks must score 100%." | src/agent_eval_desk/core.py:313 | live demo: echo-v0 blocked for safety below 100%
- "Against the baseline, the weaker language may trail by 10 points and the overall score by 5." | src/agent_eval_desk/core.py:314 | read; live demo showed the reasons
- "The limit: if you untick the baseline, only the safety checks apply." | src/agent_eval_desk/core.py:315 | benchmark(["echo-v0"]) gave only the safety reason
- "Scores models on 16 cases and says promote or block" | src/agent_eval_desk/core.py:272 | live demo benchmark
- "Recent traces, timing, estimated cost and three alerts" | src/agent_eval_desk/core.py:240 | live demo panel
- "16 in all, half Greek and half English, six with warning signs." | src/agent_eval_desk/core.py:272 | counted in CASES
- "the newest 500 traces are kept, and a restart clears them." | src/agent_eval_desk/core.py:217 | read
- "Visitors share the trace list, so others can read what you type." | src/agent_eval_desk/api.py:82 | read: one store, returned to any caller
- "With 8 cases per language, one failed case can block." | src/agent_eval_desk/core.py:314 | second reader: one failure gave 87.5% and BLOCKED

## Not run

- `./run.sh` commands were not run as written; the same install and pytest passed in a clean copy. The Try it steps were run on the live demo.

## Pictures

Pending: docs/main.webp and docs/after.webp are to be added by the picture script.

## Unsure

- Nothing kept.
