# Claims

- "The model proposes, the gate decides." | src/covroad/draft.py:58 | pressed Draft with AI on the live address: first reply failed the schema check, the repair passed; the merge route runs the gate
- "The model proposes, the gate decides." | src/covroad/api.py:94 | posted a failing rule to /api/merge: 409
- "A rule that matches one actor by name is refused." | src/covroad/engine.py:124 | live: "pinned to one actor" failed two checks and the merge was refused; template plus actor neq passes this check (probe), so the claim names eq and in
- "An empty name box or a failing gate stops the merge." | src/covroad/api.py:91 | posted a blank approver and a rule with an empty runbook: both 409
- "Coverage comes from replay." | src/covroad/engine.py:139 | read coverage(): attack variant and baseline only
- "A technique counts when a merged rule fires on its staged attack and raises at most 3 alerts on normal traffic." | src/covroad/engine.py:140 | read NOISE_CAP and coverage()
- "Rules claimed is 5 of 12 attack techniques, but Proven by replay is 3." | src/covroad/engine.py:165 | after Reset demo on the live address the top row read 5 / 12 and 3 / 12

## Not run

- none of the Try it steps; all were run on the live address with a headless browser.

## Pictures

- pending

## Unsure

- none
