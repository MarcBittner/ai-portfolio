# Claims

- "Code picks the next step, not the model." | src/rxdesk/resolver.py:70 | worked five items with no model
- "Fixed rules read the claim facts and counter notes." | src/rxdesk/resolver.py:70 | same run
- "The limit: notes are read by keyword patterns, so other wording is missed." | src/rxdesk/resolver.py:24 | note_flags on a rash note returned nothing
- "Messages are checked before approval." | src/rxdesk/service.py:80 | pressed Try an unsafe message; pytest edited-message case
- "The checker looks for numbers not in the draft's facts or the step's evidence, listed medicine names and some advice or promise phrases." | src/rxdesk/drafts.py:66 | unsafe message listed all four reasons
- "The limit: add the reference number and "your request was approved" passes." | src/rxdesk/drafts.py:14 | check() returned no problems
- "A noted allergy locks the interaction override." | src/rxdesk/resolver.py:147 | worked RX-1047
- "The lock depends on words such as hives or allergy." | src/rxdesk/resolver.py:28 | same run
- "The limit: "rash" is not one of them." | src/rxdesk/resolver.py:28 | note_flags returned nothing
- "An override needs a written reason." | src/rxdesk/service.py:78 | pytest test_override_needs_a_reason
- "It needs at least ten characters, not counting spaces at the ends." | src/rxdesk/service.py:13 | read MIN_REASON and the condition
- "The limit: the text is not judged, and there is no sign-in." | src/rxdesk/service.py:78 | read approve and views
- "An actioned claim is not approved twice." | src/rxdesk/service.py:100 | pytest second approval returned 409
- "The status changes only if the claim is still open." | src/rxdesk/service.py:100 | read the conditional update
- "Rules: overdue refills and reject codes 07, 65, 70, 75, 76, 79 and 88." | src/rxdesk/resolver.py:12 | listed REJECTS
- "An early refill is due again at 75% of the days supply, rounded up to whole days." | src/rxdesk/resolver.py:66 | pytest refill date test

## Not run

- Live address: refused by this session's network, so the Try it steps were run on a local server of the same code.
- A real model gateway: not available.
- PostgreSQL or another database: only SQLite was run.
- Docker build: not run. The commands above were run instead, on another port.

## Pictures

Pending. A script adds them.

## Unsure

Nothing.
