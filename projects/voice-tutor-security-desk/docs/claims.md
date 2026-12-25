# Claims checked for the README

- "The signed-in learner decides what a tool may read." | src/tutorsec/turn.py:56 | live "Another learner's voice" refused; grant_premium refused
- "Card, phone and email patterns are masked before the model sees the text." | src/tutorsec/turn.py:13 | live card and phone sample; turn.redact probes: dotted card masked as PHONE, 555-1234 not masked
- "Text that still matches an injection pattern after masking is not sent to the model." | src/tutorsec/turn.py:87 | live spoken injection: nothing sent
- "A reply that repeats the hidden marker is withheld." | src/tutorsec/turn.py:92 | code read; tests/test_desk.py passes
- "A fixed practice line is marked as such." | src/tutorsec/model.py:11 | live turn labelled with the fallback model
- "The deploy workflow is **blocked** with five findings and a diff." | src/tutorsec/prcheck.py:26 | live walk: 5 rows, blocked; after the fix no rows, allowed
- "Three invented learners, nine invented credentials, a generated audit log." | src/tutorsec/secrets.py:1 | len(secrets.ROWS) is 9

## Not run
- Dockerfile build: not run (no image builds in this batch).

## Pictures
- Pending: added later by script.
