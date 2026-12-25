# Claims

- "It counts sessions cut off and new sessions turned away, and no model takes part." | src/desktop_release/sim.py:rollout | pytest tests/test_core.py; sim.py imports no model client
- "A draining server takes no new sessions and is patched when its last one ends." | src/desktop_release/sim.py:rollout | test_safe_order_never_cuts_a_session_at_any_setting
- "the app stores nothing" | src/desktop_release/api.py | read: no database, file write or server-side state
