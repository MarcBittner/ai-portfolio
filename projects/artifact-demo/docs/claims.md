# Claims

- "Code computes the findings." | src/artifactdemo/physics.py:204 | verify with ThetaJA 0 returned true; pytest
- "The server re-checks a change at approval." | src/artifactdemo/api.py:96 | read the decision handler
- "Each rule needs one named lead." | src/artifactdemo/api.py:92 | browser: the other lead was refused with the message
- "The parts list export waits for the findings." | src/artifactdemo/api.py:119 | browser: button disabled with 5 open, CSV after 0
- "It answers 409 while any finding is open." | src/artifactdemo/api.py:119 | read; pytest
- "A model is optional and its change is re-checked." | src/artifactdemo/proposer.py:80 | read; stub gateway probe
- "Draws the board; drag to pan, scroll to zoom" | web/src/Canvas.tsx:100 | read the handlers
- "Five rules cover regulator heat, capacitor voltage margin, LED current, pull-up timing and decoupling." | src/artifactdemo/physics.py:18 | re-check table shows five rows
- "Press Clear the remaining to approve a fix for each open finding, then press Export BOM." | web/src/App.tsx:118 | browser: 0 findings, CSV shown

## Not run

- No public address is listed, so the steps were run on a local server with a headless browser.
- No real model: a stub gateway stood in.

## Pictures

pending

## Unsure

none
