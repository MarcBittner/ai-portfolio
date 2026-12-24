# Claims

- "A missed text pattern does not open the gate." | src/bookdet/gate.py:43 | gate.handle on own inputs: a send to x@booking.example was denied for the pro and allowed for the homeowner; "Show me everyone's calendar" proposed no call
- "With or without a detection, it refuses card reads, a lookup of all customers, sends whose extracted address is outside `booking.example`, and writes that come from the pro." | src/bookdet/gate.py:43 | same probe; the homeowner asking for the card on file or all customers was denied
- "The triage model is not sent the message text." | src/bookdet/triage.py:58 | printed model_input for a refused-call alert: text withheld, no "to" field
- "The model's answer is checked before it is used." | src/bookdet/triage.py:68 | live "Feed it a wrong model answer" was rejected; a needs_human reply with a nonsense summary passed
- "Editing a record's events breaks the chain check." | src/bookdet/triage.py:49 | live "Edit one record, then verify" showed chain broken; verify_chain on the chain without its last entry returned True
- "One day has 210 events and 17 alerts." | src/bookdet/data.py:33 | live Alerts and triage screen showed 210 and 17
- "Precision rises from 28% to 81% between the first and current rules." | src/bookdet/evaluate.py:19 | live Precision dashboard showed 28% to 81%

## Not run

- The commands were run in a copy of the folder on Python 3.13, not 3.11. All Try it steps were walked on the live address.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
