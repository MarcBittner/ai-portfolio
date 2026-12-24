# Claims

- "A diagnosis lists its evidence." | src/oncall/rules.py:197 | ran triage on T-1041 to T-1047: each matched with high confidence; T-1041 showed three evidence links
- "The limit: after a fix, those links can highlight other lines or nothing." | src/oncall/state.py:104 | second reader on T-1041: after the fix the events link highlighted another line
- "A wrong fix leaves the cluster broken." | src/oncall/state.py:134 | applied each "wrong" option on the seven tickets: each returned no-change
- "Some options are refused." | src/oncall/state.py:131 | applied the blocked option on each ticket: outcome blocked; cluster health unchanged
- "Choosing one records the refusal and leaves the cluster as it was." | src/oncall/state.py:131 | as above, on T-1042
- "A reply is checked before it is marked sent." | src/oncall/state.py:175 | approved the seven drafted replies; approval goes through the six checks
- "The limit: these are word matches, so filler with the right phrases passes, and a later API call can replace a sent reply." | src/oncall/state.py:30 | sent "because we fixed helm going forward" plus filler words: ticket resolved
- "A visitor's shift idle for over 6 hours is cleared on a later data or health request." | src/oncall/state.py:253 | read the code; not waited 6 hours
- "State: past 300 shifts, adding a new one drops the least recently used." | src/oncall/state.py:261 | read the code; not filled past 300
- "Targets for first mitigation are 30, 60 and 240 minutes by severity." | src/oncall/scenarios.py:175 | handoff and queue showed targets
- "Nothing leaves the app." | src/oncall/state.py:175 | read state.py and server.py: no outbound call

## Not run

- The live demo address: this session's network refuses the host. The Try it steps were done on a local copy in Chromium.
- Python 3.11: run here on Python 3.13.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- The app's intro screen names a company. The README does not; a screenshot of the first screen would show it.
