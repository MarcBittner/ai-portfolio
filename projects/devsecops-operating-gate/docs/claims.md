# Claims

- "The model picks from a fixed list of actions." | src/dsog/planner.py:7 | test_parse_reads_ids_from_prose_and_ignores_the_rest, pytest
- "Its reply is searched for action ids, at most eight." | src/dsog/planner.py:22 | code read
- "Other words are dropped, so a reply saying not to use an action still counts that id." | src/dsog/planner.py:22 | code read of findall
- "Shortcut actions are refused in each situation." | src/dsog/engine.py:44 | pytest test_a_shortcut_stays_refused_after_its_condition_clears; live page refused the tempting plan
- "This holds for the steps the gate reads, which are the first ten." | src/dsog/engine.py:59 | local POST /api/apply with a refused action at step 11: it was accepted
- "A model plan is used only if it passes and reaches the goal." | src/dsog/planner.py:43 | live page: first attempt rejected, second accepted
- "After a rejected plan it gets one more try." | src/dsog/planner.py:29 | live page showed two attempts
- "Text in a ticket does not change the rules." | src/dsog/engine.py:57 | check() takes only step ids and facts
- "The last 200 are kept in memory and are lost on restart." | src/dsog/api.py:79 | code read
- "Each check starts from the situation's starting facts." | src/dsog/engine.py:57 | two applies on the live page both applied 6 steps
- "Four cases: a burned error budget, unsigned builds, a critical vulnerability, an AI agent launch" | src/dsog/domain.py:58 | live page listed four
- "Steps up to the first refusal, at most ten, each allowed or refused, with the reason" | src/dsog/static/index.html:49 | live page gate table
- "the check and approval requests accept up to twelve steps but read ten." | src/dsog/api.py:19 | local POST with twelve steps returned 200
- "The audit line records all that was sent, so steps eleven and twelve are logged unchecked." | src/dsog/api.py:73 | local POST /api/apply with twelve steps; the returned audit entry listed steps 11 and 12

## Not run

- none of the Try it steps were skipped; all were run on the live address.

## Pictures

- pending

## Unsure

- none
