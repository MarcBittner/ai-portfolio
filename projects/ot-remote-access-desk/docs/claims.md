# Claims

Run on a local copy with `uvicorn ot_access.api:app`, a stand-in model gateway and a headless browser.

- "The request becomes write access to one pump controller for 30 minutes, held for approval." | src/ot_access/broker.py:35 | pressed the first scenario on a local copy
- "Code makes the decision, not the model." | src/ot_access/broker.py:13 | stand-in model named a pump for "Give me access to everything"; verdict moved from deny to allow
- "The model cannot undo a write the rules found." | src/ot_access/parse.py:59 | read parse.py; "Bump the pump speed to 80" parsed as read; tests cover a model saying read for a safety bypass
- "Each command is checked when sent." | src/ot_access/broker.py:91 | sent safe, too-high, other-device and after-expiry commands
- "The record is chained by hash." | src/ot_access/broker.py:142 | read verify(); edited copy failed the check
- "Counts come from the record." | src/ot_access/review.py:54 | read the review builder; pressed Write the review
- "Write sessions get at most 30 minutes and read sessions 60, on a simulated clock that does not follow real time." | src/ot_access/world.py:43 | read MAX_MINUTES
- "Reset clears it, and so does the next request once 40 are stored." | src/ot_access/broker.py:61 | read request()
- "Anyone who can call the app can name the operator." | src/ot_access/api.py:76 | the approve call takes the approver id from the request body

## Not run

- Live address: this session's network does not allow it. All Try it steps were done on a local copy.
- A real model: none was available.

## Pictures

Pending.

## Unsure

None.
