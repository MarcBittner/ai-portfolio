# Claims

- "No model runs: the answers are stored with the sample data." | src/evaldesk/data.py:49 | read; no model call in the code
- "The score shows its working." | src/evaldesk/core.py:33 | live: Harbor shows 30, 25, 20, 15 and 10 points; opened SQL
- "The check is shown as code." | src/evaldesk/evals.py:44 | page shows inspect.getsource of the function; constants are outside it
- "Before and after use the same questions." | src/evaldesk/core.py:56 | live Harbor: 2 of 6, then 6 of 6
- "The review asks for proof first." | src/evaldesk/core.py:86 | live: Draft QBR before the comparison said Missing evidence, after it Evidence attached
- "The checks are narrow on purpose." | src/evaldesk/evals.py:15 | called grounded() with "not" added to the 60 days sentence: passed at 89%
- "Grounding compares words and digits." | src/evaldesk/evals.py:15 | same run; "sixty days" also passed
- "Visitors share one set of data, so a comparison run by one person shows up in the draft for the next." | src/evaldesk/api.py:25 | read; one connection in module state
- "It does not require the new prompt to be better." | src/evaldesk/core.py:86 | read: the text is built from any stored comparison
- "Press **Compare with the new prompt**. The new prompt passes 6 of 6, and no trace that passed before fails." | src/evaldesk/core.py:70 | live walk

## Run
Live address (agent-eval-account-desk.demo.tanglement.ai, same app as the .dev one, which the test browser could not load): Try it steps 1 to 5. Local: the Run it commands, pytest 10 passed.

## Not run
Nothing from Try it.

## Pictures
Pending.
