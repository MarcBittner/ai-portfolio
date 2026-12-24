# Claims

- "A card marked high risk shows the trial run: 29 reconcile steps and at most 1 extra machine." | src/lifecycle/gate.py:106 | pressed the chip on the live page: card said high risk, 29 reconcile steps, peak extra hosts 1
- "**The agent proposes, and a different name has to approve.**" | src/lifecycle/gate.py:164 | decide with agent:x, agent:operator, bob refused; human:invented-name accepted (TestClient)
- "The agent code makes proposals and does not call approve or apply." | src/lifecycle/agent.py:141 | read agent.py: its only gate call is gate.propose
- "Approval needs a name that starts with `human:` and differs from the requester's." | src/lifecycle/gate.py:166 | live buttons Approve as an agent and Approve my own change: agent_cannot_approve, self_approval
- "The limit: there is no sign-in, so a caller can type any such name." | src/lifecycle/api.py:133 | decide with approver human:invented-name returned ok
- "**The plan comes from the real controller.**" | src/lifecycle/gate.py:108 | tests pass: dry run ticks equal the real settle; live dry run 29 steps matched 29 log entries
- "The limit: it shows the fleet as it was when you asked." | src/lifecycle/gate.py:108 | proposed (no block expected), applied, injected no free hosts: cluster showed Blocked
- "**The model does not choose the change.**" | src/lifecycle/agent.py:103 | stubbed model reply: proposal change stayed upgrade agents-prod 1.31
- "A text filter drops some briefings, for example one saying "low risk" or one with digits that are not in the facts." | src/lifecycle/narrate.py:27 | tests with stubbed replies 'low risk' and '999 minutes' give the template
- "The limit: other wording or spacing and numbers spelled as words pass, and some wrong-shaped replies fail the request." | src/lifecycle/llm.py:39 | stub 'Thirty hosts could be lost.' shown as model text; stub without choices raised KeyError
- "**A request without a known verb gets no change.**" | src/lifecycle/agent.py:60 | asked 'make it faster', 'fix the prod cluster', 'restart agents-dev': all abstained
- "The limit: the parser matches verbs and cluster names as pieces of text, so "do not upgrade agents-dev to 1.31" is still read as an upgrade." | src/lifecycle/agent.py:25 | asked it: pending proposal; 'agents-prod-2' also read as agents-prod
- "An upgrade of a pool with no slack first adds a surge node, and with no free machine it stops at that pool." | src/lifecycle/world.py:171 | live run with fault: Blocked at pool builders
- "the app refuses a delete applied under a name that starts with `agent:`; other spellings pass." | src/lifecycle/gate.py:74 | live button Agent applies a delete: agent_cannot_delete
- "It also does not refuse an agent applying an approved upgrade or resize sent straight to the API." | src/lifecycle/gate.py:183 | TestClient: apply with actor agent:operator on an approved upgrade returned ok

## Not run
- `git clone` in Run it: the repository was already checked out; the commands after it were run in a fresh copy of the folder.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure
None.
