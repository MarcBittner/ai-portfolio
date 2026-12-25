# Claims checked for the README

- "The model only words the handover note." | src/pumpdesk/api.py:61 | Read the code: the case is complete before the note is asked for. Ran the app without a model: the diagnosis and draft were there
- "The note is checked before it is shown." | src/pumpdesk/ai.py:23 | Passed notes to the check by hand. Refused: another tag, a number not in the readings. Accepted: "P-101A is healthy. No action is needed.", swapped numbers and number words
- "A cause needs a clear lead." | src/pumpdesk/agents.py:118 | Opened P-412 in the local app: cause not clear yet, inspection draft
- "Value waits for a technician." | src/pumpdesk/ledger.py:56 | Approved and confirmed P-101A, rejected P-205B: only P-101A counted
- "It shows a net value of $245,500 from the confirmed job, and your reason under **Field feedback for the product team**." | src/pumpdesk/ledger.py:59 | 14 hours x $18,000 - $6,500 = $245,500. Read in the local app
- "The last 12 hours are compared with the first 72 of a seven-day history." | src/pumpdesk/agents.py:45 | Read the code
- "Readings from directly connected equipment are included, so a fault on a standby pump can be blamed on the pump you opened." | src/pumpdesk/agents.py:143 | Added drifting sensors to P-101B and kept P-101A steady: P-101A was given the bearing cause
- "Optional chat endpoint at `/v1/chat/completions`, sent no key or model name" | src/pumpdesk/ai.py:49 | Read the code: no key and no model name are sent, and a reply in the usual chat format is expected

## Not run

- The live address: blocked by the network here. Steps 1 to 5 were done on the app running locally.
- A real language model: none was available. The check was tested with notes written by hand.
- The Docker image: there is no Docker service here.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
