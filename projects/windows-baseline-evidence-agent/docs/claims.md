# Claims

- "Code decides which controls hold." | src/wbe/engine.py:103 | local walk: scan of APP-SRV-02
- "Each control is a function of the export." | src/wbe/engine.py:28 | read of CONTROLS
- "The limit: it trusts the export, which can be typed by hand." | src/wbe/api.py:87 | read of scan(): a pasted export is assessed as given
- "The model only drafts a fix script." | src/wbe/draft.py:1 | read of draft and api
- "Code checks the draft before a reviewer can use it." | src/wbe/api.py:128 | read of _model_script; pytest passed
- "A draft that fails cannot be approved, though an earlier one that passed stays available." | src/wbe/api.py:172 | read of decide()
- "The check is narrow." | src/wbe/guard.py:23 | Python calls to check_script
- "It does not check registry paths or other parameters." | src/wbe/guard.py:52 | Python: a Set-ItemProperty on another path with -Value 1 was accepted for W06
- "A reviewer must still read the script." | src/wbe/guard.py:52 | see next line
- "For the administrators group, a draft that drops `-WhatIf` passes the check, and run for real it would remove administrators." | src/wbe/guard.py:52 | Python: the W08 pipeline without -WhatIf was accepted
- "The report waits for decisions." | src/wbe/api.py:195 | local walk: report locked with 11 open
- "Look at **Show report**: it stays locked until each gap has a decision." | src/wbe/api.py:195 | local walk
- "1. Start the app, choose APP-SRV-02 and press **Scan host**. The summary shows 2 of 13 controls meeting the baseline." | src/wbe/data/hosts.json:1 | local walk step 1
- "The summary shows 2 of 13 controls meeting the baseline." | src/wbe/data/hosts.json:1 | local walk step 1
- "The reviewer name is free text with no sign-in, so it does not prove who decided." | src/wbe/api.py:32 | read of Decide

## Not run

- The model draft with a real model; there is no live demo and no model endpoint here.
- `collector.ps1`: needs Windows.

## Pictures

- Pending. The picture script needs a live address and there is none; take them from a local run.

## Unsure

- None.
