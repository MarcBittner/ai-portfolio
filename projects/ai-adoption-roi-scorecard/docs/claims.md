# Claims

- "Code finds the problems, not a model." | src/roiscore/engine.py:125 | pytest passed; no model call in the rules
- "A fix waits for an approval." | src/roiscore/session.py:63 | steps run in process: apply before approve refused
- "A fix is checked before it is kept." | src/roiscore/session.py:63 | read apply(); eval reports fixes re-verified
- "At most 500 rows and 200,000 bytes." | src/roiscore/api.py:17 | read MAX_ITEMS
- "- **State:** held in memory, up to 200 sessions." | src/roiscore/session.py:92 | read Store
- "**Apply (simulated)** is refused until **Approve** was pressed with a name." | src/roiscore/session.py:47 | read approve() and apply()

## Not run

The app is not live. Steps were run in process against a local copy, not clicked in a browser.

## Pictures

None: the demo is switched off.

## Unsure

None.
