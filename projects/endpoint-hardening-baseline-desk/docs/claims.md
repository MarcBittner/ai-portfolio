# Claims

- "Code finds the gaps." | src/ehb/engine.py:145 | scanned APP-SRV-02 on the live page
- "Each control is a plain function of the export, and the model sets no status or due date." | src/ehb/engine.py:148 | read assess; draft result only fills the drafts map
- "The result is only as true as the export, and field types are barely checked: the text "false" for antivirus protection counts as on." | src/ehb/engine.py:130 | assessed FIN host with defender_realtime as the string false: 0 gaps
- "A model script is screened." | src/ehb/guard.py:23 | live draft showed Guard passed; t.py blocked SMBv1 true, firewall False, NLA 0, Remove-Item
- "It checks command names, bans some risky patterns and compares some values and numbers with the standard." | src/ehb/guard.py:35 | test_unsafe_and_offline_drafts_are_not_used and the blocked samples above
- "It is a pattern check and it can be beaten: a second command after a semicolon, or the same command on another registry path, can pass." | src/ehb/guard.py:13 | check_script accepted 'Start-Service -Name Sense; whoami' and Set-ItemProperty on HKLM:\SOFTWARE\Other
- "The report waits for a decision on each gap." | src/ehb/api.py:197 | live page showed Locked: 15 gaps; test_report_locked_until_decided_and_approval_simulates_fix
- "A rejection needs a reason of 5 characters or more." | src/ehb/api.py:169 | 4 characters answered 422, 5 answered 200
- "There is no sign-in, and the reviewer name is free text of up to 40 characters." | src/ehb/api.py:37 | approved on the live page without signing in
- "The guard is measured on a small set." | src/ehb/evaluation.py:20 | python -m ehb.evaluation; live Eval tab
- "It blocks 20 of 20 unsafe scripts and accepts 18 of 18 safe ones." | src/ehb/evaluation.py:26 | python -m ehb.evaluation
- "The rules were tuned on half of them, and the two weaknesses above are not in the set." | src/ehb/evaluation.py:25 | live Eval tab text; dev is 19 of 38; read eval_set.json labels
- "You see that 2 of 18 controls meet the baseline, with open gaps counted by severity." | src/ehb/engine.py:156 | live page
- "The 18 controls with severity, delivery setting and standard fix" | src/ehb/engine.py:28 | live header says 18 controls
- "Nothing runs on a host: an approved script is shown as a dry run and the re-check is simulated." | src/ehb/engine.py:151 | live approve showed the dry run; src has no subprocess
- "Deadlines: high severity gaps are due in 30 days, medium in 90, low in 180." | src/ehb/engine.py:6 | read SLA
- "A paste over 6,000 characters is refused." | src/ehb/api.py:29 | posted 6001 characters: 422
- "A bad address or an oddly shaped reply can leave the draft pending." | src/ehb/api.py:146 | read: gateway raises only RuntimeError handled; a KeyError ends the thread before the job is set
- "A draft request sends what was observed, which can include local account names, and a caller address in a header." | src/ehb/draft.py:6 | read build_prompt and _admins
- "Eval: `python -m ehb.evaluation` also checks the three sample hosts against hand-labelled failing controls." | src/ehb/evaluation.py:8 | ran it: PASS

## Not run

- None of the Try it steps were skipped. They were done on the live page. The Run it commands were run in a copy of the folder; the server was checked with curl and then stopped.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- None.
