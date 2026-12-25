# Claims checked for README.md

- "Code decides, the model explains." | src/jobagent/llm.py:62 | pressed Explain on the live page; plan and status came without it
- "Numbers are checked." | src/jobagent/llm.py:42 | read of grounded(); the reader tries it locally
- "Candidates are contacted only after approval." | src/jobagent/session.py:88 | live Run before Approve gave "approval required before this agent acts"
- "A tried approach is not proposed again." | src/jobagent/engine.py:176 | live second plan was team-story after personalised-opening failed
- "Freedom is earned." | src/jobagent/session.py:113 | live: promoted sourcing after two approved runs
- "A search exactly at half, at the floor or at the waiting limit raises nothing." | src/jobagent/engine.py:196 | edge-cases sample has no finding in the Eval tab

## Not run

- Docker image build.
- The **Bring your data** tab with a pasted search.

## Pictures

Pending.

## Unsure

None.
