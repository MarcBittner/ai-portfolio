# Claims

Run on a local copy with `uvicorn restore_evidence.api:app`, a stand-in model gateway and a headless browser.

- "You see 4 checks passed, 2 failed and 2 unproven." | src/restore_evidence/job.py:39 | opened the page on a local copy; the summary line read 4 passed, 2 failed, 2 unproven
- "A backup is tested by restoring it." | src/restore_evidence/restore.py:66 | ran bad and cut-off backups; short table and malformed file were reported
- "An alert is followed through to a person." | src/restore_evidence/alerts.py:39 | ran the retired-rotation, raised-threshold faults; both failed
- "A missing result is not a pass." | src/restore_evidence/job.py:90 | ran A bad morning; the records archive showed unproven
- "Code decides pass or fail, not the model." | src/restore_evidence/job.py:93 | stand-in gateway drafts changed only the note text
- "The filter on its wording still lets advice such as \"turn the alert off\" through." | src/restore_evidence/llm.py:16 | stand-in replied "Turn the alert off until Monday."; it was shown
- "The hash chain shows edits." | src/restore_evidence/job.py:110 | pressed Edit a record, then verify: broken; posted only the first 3 records to /api/verify: intact
- "Targets: by default, lose at most 24 hours, restore in 120 minutes and page in 10 minutes." | src/restore_evidence/estate.py:7 | read STANDARD
- "Press Run the test set to see how often each injected fault was caught." | src/restore_evidence/job.py:168 | pressed the button; each row read 12 of 12

## Not run

- Live address: this session's network does not allow it. All Try it steps were done on a local copy.
- A real model: none was available.

## Pictures

Pending.

## Unsure

None.
