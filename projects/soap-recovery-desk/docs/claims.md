# Claims

- "A backup counts only after a restore test." | src/soapdesk/desk.py:191 | live and local: gate red after Run backup, green only after Test restore passed
- "It checks that the certificate is trusted and in date, that the message has not expired, and that both digests and the RSA signature match." | src/soapdesk/wssec.py:141 | live: expired certificate and untrusted certificate refused; pytest: altered body and stale timestamp refused
- "The sender sets the expiry, with no upper limit." | src/soapdesk/wssec.py:146 | a second reader sent a trusted message with a lifetime of 4000 days: passed
- "Database evidence is read from the running server." | src/soapdesk/hardening.py:56 | live: Fix on EX-DB-01 showed SHOW password_encryption = scram-sha-256 with a time and hash
- "A draft with digits found nowhere in the facts, or a plain word such as skip or disable, is replaced by a plain note." | src/soapdesk/note.py:21 | pytest test_note_that_invents_or_weakens_is_dropped passed
- "Four boxes at the top show the cut over gates." | src/soapdesk/desk.py:185 | live: four boxes read Not ready at start
- "Compare 200 members" | src/soapdesk/desk.py:171 | live: 200 compared, 200 differences, then no differences
- "Evidence of a pass older than 30 days is marked out of date." | src/soapdesk/hardening.py:8 | EVIDENCE_DAYS = 30, read, not waited for

## Not run

- `export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres`: run against a local PostgreSQL 16 over a socket instead of this address. The image uses PostgreSQL 15. No Docker image was built.

## Pictures

pending
