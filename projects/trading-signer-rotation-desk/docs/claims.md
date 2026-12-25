# Claims

Local runs: `pip install -e '.[dev]'`, `pytest`, `python -m signdesk.evaluate`. Live: headless Chromium, 2026-12-24.

- "Rules block, a model cannot unblock." | src/signdesk/review.py:33 | read review(); live Debug change stayed blocked
- "A change with a blocking rule finding stays blocked whatever the model says." | src/signdesk/review.py:33 | read review()
- "A model flag counts only when its quote is found in the added lines, whole or as a fragment over 8 characters." | src/signdesk/review.py:33 | live: two model flags with a line not in the change were dropped
- "It then asks for a person, unless a rule has already blocked the change." | src/signdesk/review.py:33 | read review()
- "The model cannot argue an action down." | src/signdesk/triage.py:70 | live: model said no_action and was overruled
- "Detectors set the minimum action." | src/signdesk/triage.py:22 | read detect() and triage()
- "A stronger one needs a real event cited, and the model alone can raise it no further than a freeze." | src/signdesk/triage.py:70 | read triage()
- "Revoking the current key has no overlap." | src/signdesk/rotation.py:91 | live approve: old signatures accepted False
- "A normal rotation keeps the old key accepted until you end it." | src/signdesk/rotation.py:56 | live rotate, then End overlap
- "Revoking drops the current one at once, while an older key still in overlap stays." | src/signdesk/rotation.py:91 | live approve revoke_key
- "A failed rotation leaves the current version." | src/signdesk/rotation.py:31 | live both failing variants
- "A key that fails its probe is disabled." | src/signdesk/rotation.py:56 | live: v3 disabled, v2 stayed current
- "A secret that fails its test is discarded." | src/signdesk/rotation.py:46 | live failing secret test
- "A small model can miss things, such as the quiet role change." | src/signdesk/samples.py:22 | live "Tidy up tags" read rules pass
- "Above $10,000 needs two of three approver names, and $100,000 is the most for one withdrawal." | src/signdesk/signer.py:14 | read limits; live $60,000 with one approver refused
- "keys live in process memory, a desk id kept in the tab's session storage, at most 200 desks." | src/signdesk/api.py:17 | read desk()

## Not run

- Run with `--port 8080`: run on another port instead.

## Pictures

Pending.

## Unsure

None.
