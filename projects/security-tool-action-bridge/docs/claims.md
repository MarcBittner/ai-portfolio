# Claims

Where each README sentence is backed, and what was run to try to break it.

- "The call for `LT-FIN-014` is refused, because two laptops carry that name." | tests/test_engine.py:27 | pytest; counted by hand in sample.py: serials PF4K7Q2M and PF2A9X0C; walked in Chromium
- "The page shows that taking the match seen last would isolate the Payroll laptop." | tests/test_engine.py:32 | pytest; by hand: 10:19+01:00 is 09:19 UTC, later than 10:16+01:00, which is 09:16 UTC
- "The bridge finds its first request at the console, sends nothing twice, and shows "Isolated"." | tests/test_engine.py:44 | pytest: one write and one job after the late answer; walked in Chromium
- "Four alerts, each with one thing that makes the agent's call unsafe to send as it is" | src/action_bridge/sample.py:178 | counted in sample.py; pytest and Chromium: the first Run call is refused on all of them
- "Each console's own field names, and which values joined the records" | src/action_bridge/engine.py:268 | table on the page compared with FIELD_NAMES
- "The requests sent for this call, with their answers" | src/action_bridge/engine.py:176 | log on the page after a timeout and read-back
- "A GUID or MAC seen on two serials is ignored, because cloned disks and shared docking stations copy them." | src/action_bridge/resolve.py:32 | pytest: test_machine_guid_from_a_cloned_image_is_not_used; both cases seen on the page
- "A shared hostname does not join two records." | tests/test_resolve.py:21 | pytest: two serials, and one record without a serial
- "The model proposes and code decides." | tests/test_engine.py:114 | pytest with six wrong answers; Chromium with a mock gateway
- "In this EDR a second request opens a second job, and one release then leaves the host cut off." | tests/test_engine.py:55 | pytest
- "A timeout means unknown." | tests/test_engine.py:44 | pytest: before and after the console acts
- "Each console has its own check for "in force", and the bridge reads it before it says "Isolated"." | src/action_bridge/engine.py:198 | pytest: test_cloned_runner_needs_a_person_and_ok_is_not_proof; code read: _prove alone sets this status
- "`records.py` maps six record formats to the same fields." | src/action_bridge/records.py:12 | counted: harrier, otter, cobalt, ferry, cloud, dhcp
- "After 8 seconds without an answer, or without a gateway, the rule in code decides and the page says so." | src/action_bridge/agent.py:13 | container against a socket that never answers: 8.3 s in Chromium on 2026-12-25; no gateway and a dead address too
- "The app keeps the 200 most recent, and a restart clears them." | src/action_bridge/api.py:16 | pytest; 400 visitors against the container used 46 MB on 2026-12-25
- "The four calls are fixed." | src/action_bridge/sample.py:178 | counted in sample.py
