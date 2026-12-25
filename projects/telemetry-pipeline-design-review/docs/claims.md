# Claims

- "Code finds the problems, and the model is only asked to explain one." | src/tpreview/engine.py:142 | live demo Explain: a sentence from the small fallback model under a finding from code
- "Digit groups in a reply are compared with the text sent to the model, and a new one brings in a template." | src/tpreview/llm.py:41 | pytest
- "Apply is refused until the finding is approved." | src/tpreview/session.py:63 | live demo: Apply before Approve showed "approval required before apply"
- "Approve is refused on a sign-off finding when the change touches four or more orgs." | src/tpreview/session.py:47 | live demo: blocked dialog on the five-org migration; sampling-controller (4 orgs) shows Blocked
- "Press **Analyze the sample**. Eleven problems appear, ranked by priority." | src/tpreview/engine.py:142 | live demo: 11 cards

- "Then open port 8030 on your own machine." | src/tpreview/api.py:36 | uvicorn started locally with a port flag, page answered 200

## Not run

None of the Try it steps.

## Pictures

Pending.

## Unsure

Nothing.
