# Claims

- "Findings and severity come from code." | src/access_gov/agent.py:122 | eval and live run without using model text
- "Its text is not checked against the findings." | src/access_gov/llm.py:41 | code read: only length and markup are checked
- "The agent has four read tools and no write tool." | src/access_gov/guard.py:10 | code read of READ_TOOLS
- "A tool call naming an app or company outside the review is refused." | src/access_gov/guard.py:41 | live button 3
- "A second check runs before a finding is reported." | src/access_gov/agent.py:122 | eval with and without
- "Approval has limits." | src/access_gov/campaign.py:46 | code read and pytest
- "It must name the assigned reviewer, not the account under review." | src/access_gov/campaign.py:46 | pytest
- "A change that would deny a software identity's recent calls needs a tick." | src/access_gov/gate.py:98 | code read
- "There is no sign-in, so a caller can type any reviewer's name." | src/access_gov/api.py:36 | code read of DecideReq
- "a run allows 400 tool calls." | src/access_gov/guard.py:28 | page scope panel
- "The server keeps the last 20 runs in memory." | src/access_gov/api.py:88 | code read
- "Eval: with the second check the 12 planted problems are reported; without it the 3 look-alikes are too." | src/access_gov/evaluate.py:1 | ./run.sh eval: 12 and 15 reported
- "Data: 28 grants across the five apps in scope, with 12 planted problems and 3 look-alikes." | src/access_gov/truth.py:1 | live page text

## Not run

- none of the Try it steps were skipped; all were run on the live address.

## Pictures

- pending

## Unsure

- none
