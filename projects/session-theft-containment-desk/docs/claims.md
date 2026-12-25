# Where the claims are backed

- "The accounts, events and systems are invented." | src/containdesk/evidence.py:15 | read: the events are fixed lines in this file, and the addresses are from ranges reserved for documentation
- "The table **What the attacker still has** shows six items, each with its evidence and one action to remove it." | src/containdesk/evidence.py:41 | counted by hand: e1, e2, e4, e5, e6 and e7 of the ten events; seen in a browser at 1360 and 390 px
- "Fires when one session is used on a second device from a non-company address within 60 minutes" | tests/test_containment.py:17 | `pytest -q`; by hand, 09:02 to 09:14 is 12 minutes, and the VPN case stays on one laptop
- "**An accepted request is not proof.**" | tests/test_containment.py:63 | `pytest -q`; also a system that accepts and changes nothing, "test_an_accepted_step_that_changed_nothing_stays_open"
- "**A retry reads first.**" | tests/test_containment.py:92 | `pytest -q`; also with a second approval in between, which used to send the step twice
- "**Approval covers the ticked actions only.**" | tests/test_containment.py:156 | `pytest -q`, "test_only_approval_makes_a_permit"
- "**The way in is closed before the session is ended.**" | src/containdesk/evidence.py:56 | `pytest -q`, "test_the_exposed_password_is_reset_and_the_extension_goes_before_the_session_ends"
- "**A model may word the summary, not choose the actions.**" | tests/test_ai.py:32 | `pytest -q`, and the container against a stand-in model that called the app benign: the page fell back to rules
- "If the model fails, takes longer than 15 seconds or its summary is rejected, fixed rules write the summary and the page says why." | src/containdesk/ai.py:9 | `pytest -q` with a dripping reply; the container with no address, a dead address and a model that hangs
- "A restart of the server puts it back to the start." | src/containdesk/api.py:20 | the container restarted under an open page at 390 px
