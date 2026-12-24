# Claims: joiner-leaver-scim-desk

Runs were local: the app from the Run it block, driven with a headless Chromium, and the tests on Python 3.13.18 and 3.11.18 (10 passed on both).

- "The model only words the note." | src/jlsync/api.py:62 | read `handle`: `sync.run` comes before `note.write`; a fake gateway recorded the request: name, change, "Changes applied: 5", "Failed systems: Jira"
- "A note that leaves out a failure is thrown away." | src/jlsync/note.py:21 | fake gateway answered "Marcus is fully offboarded." with Jira down: template used, source "model note left out the failure in jira"
- "The check looks for names, not meaning: "Jira is finished" got through." | src/jlsync/note.py:19 | `note.write` with a stub model that said "Marcus: Jira is finished." and Jira failed: accepted
- "It works without a model." | src/jlsync/note.py:51 | no `LLM_GATEWAY_URL`: "Template (no model configured)"; URL of a closed port: "Template (model unavailable)"
- "The plan comes from what the apps hold now." | src/jlsync/sync.py:27 | app: second New hire press: "already up to date, nothing sent"; retry after the outage: 2 Jira changes
- "Two Jira changes are sent, and no others." | src/jlsync/sync.py:82 | app: retry shows 2 rows, both Jira
- "A wrong one gets a 401 and changes nothing." | src/jlsync/api.py:47 | app: Send a forged event; `test_bad_signature_changes_nothing`
- "A repeated event sends only what is left." | src/jlsync/sync.py:27 | API: the same leaver event twice in a row sent 7 steps, then none; a hire event sent again, and once more with a space added, sent none
- "For an active person, the plan does not check whether an account is closed or the Mac is locked." | src/jlsync/sync.py:42 | read `plan`: neither `active` nor `locked` is read on that path
- "So a rehire gets groups back, but the accounts stay closed and the Mac stays locked." | src/jlsync/sync.py:52 | API: signed leaver, then hire, for one person: 3 steps, all "Add to"; three accounts inactive, Mac locked; the same after a retry and with a new employee ID
- "lists five kinds of mismatch that remain" | src/jlsync/review.py:10 | counted the `add` calls: no HR record, left but active, extra group, disk not encrypted, old macOS; the sample shows one of each
- "The access review does not list this." | src/jlsync/review.py:20 | API: no finding for that person after the rehire

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app, without a model.
- A real chat gateway: a fake local one was used.
- The Dockerfile: no Docker daemon here. The README does not print it.

## Pictures

- `docs/main.webp`, "HR events, the access review and the accounts of each person": opened the file, it shows the three parts, the last one cut off after two people.
- `docs/after.webp`, "The note for People Ops, with the changes that were not finished": opened the file, it shows the note and two Jira rows with "Not done".

## Unsure

None.
