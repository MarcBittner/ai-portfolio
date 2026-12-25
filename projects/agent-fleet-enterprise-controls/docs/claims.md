# Claims

- "Code decides each action." | src/fleet_controls/policy.py:1 | replay on the live page gave the same decisions before and after templates
- "The model picks from a fixed list." | src/fleet_controls/draft.py:1 | live Draft policy showed four agreed picks and one unselected model-only pick
- "The log detects edits, within a limit." | src/fleet_controls/audit.py:1 | read verify(); pytest 43 passed
- "Redaction is partial." | src/fleet_controls/redact.py:1 | read patterns; replay output shows redactions
- "The sign-in is a demonstration." | src/fleet_controls/identity.py:1 | read issue_assertion and /api/idp/assertion
- "Picks templates from a requirement and simulates them against the run and 43 labelled cases" | src/fleet_controls/evals.py:1 | live page shows 43/43 for the candidate
- "Baseline on purpose:** the starting policy fails 9 of the 43 cases. The four templates picked in Try it clear them." | src/fleet_controls/policy.py:76 | live page: 34/43 correct
- "The 14 actions are decided one by one." | src/fleet_controls/samples.py:1 | pressed Replay the run

## Not run
- nothing in Try it was skipped on the live page except reading the verification line after step 5, covered by pytest

## Pictures
- pending, added by the picture program
