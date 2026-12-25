# Claims

- "Failures are tried one at a time, in both directions." | src/bwrchange/model.py:85 | pytest; live CP-102.
- "The limit: only transmitters, input cards and power supplies are failed." | src/bwrchange/model.py:75 | Read components().
- "A changed input means verify again." | src/bwrchange/model.py:179 | Live: filter 5 showed verify again while met.
- "The licensing screen only suggests." | src/bwrchange/model.py:192 | Read screening().
- "**CP-101** is selected and reads: Return the package: 3 requirements not met." | src/bwrchange/model.py:223 | Live page showed this line.
- "No two channels share a card, and the change screens out." | src/bwrchange/model.py:228 | Live steps 3 and 4.

## Not run

- docker build: no Docker daemon here.
- "Download review record": the same record was fetched from /api/record.

## Pictures

- Pending.

## Unsure

- Nothing.
