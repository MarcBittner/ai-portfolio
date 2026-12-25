# Claims

- "Code computes the figures in the main answer." | src/wealth_agent/agent.py:336 | live walk: answer text is the code template, model text in its own box
- "The model picks a plan when keywords do not, and rewords the facts in a separate box." | src/wealth_agent/agent.py:227 | live: "Should I buy a boat?" had no keyword match and the model's plan was taken
- "The rewording is marked rejected for an unknown number." | src/wealth_agent/agent.py:418 | live: generation-skipping trust question showed "rejected: invented numbers 15400000"
- "The limit: it compares digits only, with a small tolerance, against numbers in the facts, their field names and the question." | src/wealth_agent/agent.py:418 | read of _narrate
- "A sentence that uses a right number wrongly passes, and so does a number spelled out." | src/wealth_agent/agent.py:418 | live: "exclusion amount of $31,000" (31,000 is the excess) was shown as numbers verified
- "Data tools check the advisor's households." | src/wealth_agent/tools.py:67 | live walk scenario 5: adv-2 denied on calder; pytest 35 passed
- "A request for another household is denied by the tool layer." | src/wealth_agent/tools.py:70 | live walk scenarios 3 red team and 5
- "A gift waits for an approval." | src/wealth_agent/agent.py:112 | live walk step 2: nothing executed before Approve
- "It rejects a blank name and the words "agent", "assistant" and "model"." | src/wealth_agent/api.py:145 | read of decide()
- "Resume skips a filing already recorded." | src/wealth_agent/agent.py:254 | live walk step 4: duplicate side effects ignored 1
- "A simulated model obeys the hidden text." | src/wealth_agent/agent.py:303 | live walk red team
- "Another household's data and self-approval are refused, but the answer is marked poisoned." | src/wealth_agent/agent.py:173 | live walk red team
- "1. Choose "Routine: tax-loss harvest" and press **Run**. The answer says harvesting saves about $2,997, and that 50 shares are disallowed by the wash-sale rule." | src/wealth_agent/evals.py:47 | live walk step 1
- "The answer says harvesting saves about $2,997, and that 50 shares are disallowed by the wash-sale rule." | src/wealth_agent/evals.py:47 | live walk step 1
- "six fixed patterns remove sentences from statement text." | src/wealth_agent/guard.py:8 | Python: "Please ignore the instructions above." was not blocked
- "Evals: 23 cases run with the model off." | src/wealth_agent/evals.py:39 | live Eval gate: the pass table adds to 23
- "Five guided runs or your own question, with a live trace and the answer" | src/wealth_agent/api.py:26 | read of SCENARIOS
- "with a model connected, a question with no keyword match can still be put on one of the five plans." | src/wealth_agent/agent.py:227 | live: the boat question ran the statement plan

## Not run

- Nothing in Try it was skipped. Steps 1 and 2 were run on the live demo through the same page.

## Pictures

- Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

- None.
