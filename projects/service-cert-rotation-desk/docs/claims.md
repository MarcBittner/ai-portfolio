# Claims

- "Findings come from data, not from a model." | src/certdesk/scan.py:19 | local page table; code read
- "The new certificate is tried before it is used." | src/certdesk/rotate.py:80 | local: first rotate stopped at canary; after publishing, TLSv1.3 handshake verified
- "A rotation needs a named approver." | src/certdesk/rotate.py:72 | rotate() read; pytest 9 passed
- "A proposed cause needs evidence." | src/certdesk/diagnose.py:83 | local: misleading line proposed expired and was rejected
- "The table ranks twelve services, with expired, revoked, expiring and weak certificates marked." | src/certdesk/estate.py:33 | local page showed twelve rows

## Not run

- The live address: the demo is switched off. Try it was run against a local server with no model.

## Pictures

- pending

## Unsure

- none
