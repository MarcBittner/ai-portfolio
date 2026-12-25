# Claims

- "The three controls are code, not prompt text." | src/requestdesk/agent.py:100 | live: unticked cites v2, ticked cites v4; script: "Can I release batch B-118?" handed to a person, "Is batch B-118 good to ship?" not spotted as a decision
- "Model wording is checked before it is shown." | src/requestdesk/agent.py:92 | script: faithful() accepted changed words and accepted "3" against "30"
- "Release tests run without a model." | src/requestdesk/app.py:139 | read test(): run() is called with no chat; pytest
- "Release is judged on the last test run." | src/requestdesk/app.py:149 | live: blocked with 3 of 6, released after 6 of 6 with names
- "All cases must pass with the needed controls on, and an owner must be named, plus a reviewer for regulated work." | src/requestdesk/app.py:149 | pytest release test

## Not run
- Docker image: not built (no image builds on this machine).

## Pictures
pending (added by the program)

## Unsure
none
