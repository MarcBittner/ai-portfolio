# Claims

- "A model plan is checked before it is used." | src/agent_harness/planner.py:51 | validate_plan called on an unknown tool, a bad id and an extra argument, each returned an error
- "A plan with a made-up tool name, or with no steps or more than six, is replaced by the rule plan." | src/agent_harness/planner.py:51 | code read; make_plan falls back to rules_plan on GatewayError (planner.py:102)
- "So is a model's email or status change that a keyword match does not find in the request." | src/agent_harness/planner.py:45 | code read of WRITE_INTENT
- "Held actions wait for a person." | src/agent_harness/runtime.py:162 | Risky action on the live page: both actions showed awaiting approval with nothing executed
- "With the shipped `v1` prompt, sending email and changing an issue pause the run." | src/agent_harness/prompts/v1.txt:9 | live run above
- "Posting to a channel does not, and an edited prompt can remove the pause." | src/agent_harness/policy.py:34 | Routine request posted without approval; evals --prompt v2-eager executed email with no approval
- "Hostile text meets two separate guards." | src/agent_harness/scanner.py:7 | Hostile email live: stripped with the scanner on; egress denied with red-team ticked
- "A scanner drops matching lines from what a run reads; other wording passes, and `/mcp` reads are not scanned." | src/agent_harness/scanner.py:7 | scan() on a reworded instruction returned no match
- "Behind it, email goes only to domains on the workspace's list." | src/agent_harness/tools.py:93 | red-team run live: attacker domain denied
- "Default resume does not repeat a stored side effect." | src/agent_harness/runtime.py:167 | Crash and resume live: replay_skipped, 3 effects, 0 duplicates; naive: 4 effects, 1 duplicate
- "It is stored under the run and step number." | src/agent_harness/store.py:70 | code read and the live run above
- "Five scenarios with a live trace, approvals, side effects and an audit log" | src/agent_harness/api.py:25 | live page listed five buttons

## Not run

- Model mode against the gateway: not run. All steps were done in the offline mode.

## Pictures

- pending

## Unsure

- none
