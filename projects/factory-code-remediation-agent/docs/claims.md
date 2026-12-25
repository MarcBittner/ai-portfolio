# Claims checked

- "The model picks and code edits." | src/factoryfix/domain.py:147 | read apply_fixes: edits come from code; parse() rejects an unknown fix name (pytest)
- "A blocked change is not approved." | src/factoryfix/api.py:91 | live step 3 then Approve fix pull request: refused with reasons
- "A suppression does not reach a fix pull request." | src/factoryfix/domain.py:176 | suppress on a finding line and on a clean line both gave blocked
- "The scan runs again on the patched code." | src/factoryfix/domain.py:176 | live step 3 showed findings still on lines 7 and 8 and blocked
- "Limit: the scanner knows six patterns, so a clean result does not mean the code is safe." | src/factoryfix/domain.py:18 | len(RULES) printed 6
- "It works with no model." | src/factoryfix/kit.py:61 | live step 2 rule planner; pytest unreachable gateway falls back
- "Three sample changes, with code you can edit" | src/factoryfix/domain.py:73 | page showed three case buttons

## Also seen

- A line with # nosec produced no finding.

## Not run

- The git clone line. The other commands ran on a copy with Python 3.13; uvicorn was not left running.

## Pictures

- Pending. docs/main.webp and docs/after.webp come from a script.

## Unsure

- Nothing kept that is unsure.
