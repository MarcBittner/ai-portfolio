# Claims
- "Release is refused under 95% of fields right, or if a field does worse than the version in use." | src/payerlive/main.py:release_block | tests/test_app.py::test_v2_reads_the_inbox_and_v3_is_blocked
- "The oldest of 300 is dropped, and a restart clears them." | src/payerlive/main.py:state_of | read of the code, MAX_VISITORS = 300, state held in process memory
