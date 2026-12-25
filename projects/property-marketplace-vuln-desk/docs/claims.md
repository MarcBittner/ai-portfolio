# Claims

- "Priority, owner and deadline are code." | src/propvuln/engine.py:15 | read api.py: model text reaches only the note and the report reading
- "A draft is screened for new digits." | src/propvuln/engine.py:101 | pressed Show a bad draft being caught on the live address
- "The more serious reading of a report wins." | src/propvuln/engine.py:137 | live report: the model said not reachable and the used value was yes
- "A claim of a fix does not close a finding." | src/propvuln/engine.py:33 | pressed Owner says fixed then Rescan confirms on the live address
- "Twelve findings: open ones by priority and then score, closed ones last" | src/propvuln/data.py:27 | counted FINDINGS
- "A row for each finding, mapped to SOC 2 and ISO 27001" | src/propvuln/engine.py:74 | tests/test_core.py evidence maps every finding

## Not run

- the Try it steps were run on the live address with a headless browser

## Pictures

- pending

## Unsure

- none
