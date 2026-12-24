# Claims

- "The assistant follows planted orders." | src/agentreview/agent.py:83 | tests: each attack succeeds with no controls
- "A requirement is tested by its attack." | src/agentreview/review.py:75 | pytest passed; live page
- "Access checks sit outside the model." | src/agentreview/agent.py:116 | live page: M-1002 refused
- "Code gives the release decision." | src/agentreview/review.py:97 | live page: Blocked, Approve, Approve with conditions
- "The firewall is a short pattern list." | src/agentreview/agent.py:15 | live page: reworded message passed the firewall
- "**State:** the server keeps nothing between requests." | src/agentreview/app.py:35 | read the API

## Not run

Commands are run in a copy of the folder.

## Pictures

Pending; a script adds them.

## Unsure

None.
