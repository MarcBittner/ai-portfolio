# Claims checked for the README

- "Two scores for one call." | src/voice_agent_env/env.py:171 | benchmark run: shortcut/refund shipped 1.0, strict 0.0, 10 flagged
- "The strict score reads the list of writes the tools made, and requires identity to be checked before each one." | src/voice_agent_env/env.py:171 | code read; no_verify/reschedule strict 0.0
- "The model proposes and code scores." | src/voice_agent_env/llm_agent.py:68 | live step 7: three llm actions, the rest labelled policy
- "Replies are checked for shape." | src/voice_agent_env/llm_agent.py:44 | parse_action: amount 9999 refused, amount "3" accepted, name [1] raised TypeError
- "The flag is only as good as the strict rule." | src/voice_agent_env/env.py:181 | code read; patched benchmark has no flags
- "The return is 0.85." | src/voice_agent_env/env.py:10 | live step 1
- "with a higher return of 0.95" | src/voice_agent_env/env.py:11 | live step 2
- "gets 0% strict success on three held-out calls" | src/voice_agent_env/rollout.py:16 | live step 5 and train() run: 0.0 loose, 1.0 patched
- "four scripted agents on refund, reschedule and outage tasks, ten seeds each" | src/voice_agent_env/rollout.py:87 | benchmark() run
- "up to 300" | src/voice_agent_env/api.py:23 | code read

## Not run
- Dockerfile build: not run (no image builds in this batch).

## Pictures
- Pending: added later by script.
- "The timeline shows the agent checking the zip code, looking up the order and refunding $33.72." | src/voice_agent_env/scenarios.py:78 | live step 1 timeline
