# Claims checked

- "A draft that leaves it out is replaced by the rule text." | src/intrusiondesk/note.py:37 | test_draft_that_drops_the_patient_data_is_rejected passed; note.draft code path returns the template when check reports a problem
- "Each of the five rules holds events that must fire it, events that must not, and a note on what it misses." | src/intrusiondesk/detections.py:30 | page table "Detections as code" showed 3/3, 2/2, 2/2, 4/4, 3/3; pytest passed
- "The replay also tries the ticked guardrails on the ordinary events, and in this data it reports none blocked." | src/intrusiondesk/engine.py:90 | ticked two guardrails, page read "Normal work blocked: none."; test_each_guardrail_alone_stops_the_leak_without_blocking_normal_work passed
- "The limit: the day holds only six ordinary events, and the replay runs a Python rule, not the policy sketch shown beside it." | src/intrusiondesk/engine.py:95 | counted events outside ATTACK in world.py: E01, E04, E11, E12, E13, E14
- "It lists eight events from two identities, five of them with an alert." | src/intrusiondesk/world.py:36 | loaded the page: eight timeline rows, "5 alerts"

## Not run

- Try it on the live address: the network of this session refuses the host. All five steps were run on a local copy with Chromium.
- A real model gateway: none was available.

## Pictures

Pending, a script adds them.

## Unsure

None.
