# Claims: joiner-leaver-scim-desk

Runs were local: the app from the Run it block, driven with a headless Chromium, and the tests on Python 3.13.18 and 3.11.18 (10 passed on both).

- "The model only words the note." | src/jlsync/api.py:62 | read `handle`: `sync.run` comes before `note.write`; a fake gateway recorded the request: name, change, "Changes applied: 5", "Failed systems: Jira"
- "A note that leaves out a failure is thrown away." | src/jlsync/note.py:21 | fake gateway answered "Marcus is fully offboarded." with Jira down: template used, source "model note left out the failure in jira"
- "The check looks for names, not meaning: "Jira is finished" got through." | src/jlsync/note.py:19 | `note.write` with a stub model that said "Marcus: Jira is finished." and Jira failed: accepted
- "It works without a model." | src/jlsync/note.py:51 | no `LLM_GATEWAY_URL`: "Template (no model configured)"; URL of a closed port: "Template (model unavailable)"
- "The plan comes from what the apps hold now." | src/jlsync/sync.py:27 | app: second New hire press: "already up to date, nothing sent"; retry after the outage: 2 Jira changes
- "It does not know that an event is old: a signed leaver event sent again after a rehire cut the person off again." | src/jlsync/api.py:57 | posted a signed leaver event, a signed hire event, then the same leaver event: 3 steps sent, status terminated
- "Two Jira changes are sent, and no others." | src/jlsync/sync.py:82 | app: retry shows 2 rows, both Jira
- "A wrong one gets a 401 and changes nothing." | src/jlsync/api.py:47 | app: Send a forged event; `test_bad_signature_changes_nothing`

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app, without a model.
- A real chat gateway: a fake local one was used.
- The Dockerfile: no Docker daemon here. The README does not print it.

## Pictures

Pending: `docs/main.webp` (leaver run and access review) and `docs/after.webp` (note and rows with Jira down).

## Unsure

None.
