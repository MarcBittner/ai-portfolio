# Claims in the README

- "The cache may now keep all seven." | src/cachegate/gate.py:205 | removed the built_at line in Chromium against the container and ran: seven rows say Yes
- "a full batch needs 5120 MB and the KV cache has 4096 MB" | src/cachegate/sample/change/tests/gateway_test.py:10 | 32768 tokens x 160 kB / 1024 = 5120, by hand and in tests/test_gate.py
- "Before the first line of a script runs, its process gives up the system calls that open files, start programs or reach the network." | src/cachegate/runner.py:49 | tests/escape_check.py in the container, 38 attempts refused
- "If the outputs differ, up to three more runs move one thing at a time." | src/cachegate/gate.py:208 | tests/test_gate.py, four scripts with known causes
- "60 files and 256 kB a side, 12 targets, 5 seconds a run, 25 seconds a check, three checks at once." | src/cachegate/main.py:21 | tests/test_api.py and tests/test_buildfile.py
- "A target is marked wrong when a fresh run differs from the cache and an unnamed input explains it." | src/cachegate/gate.py:166 | tests/test_gate.py: missing dep, clock beside a stale input, failure message with a time
- "Unexplained differences stay out of the cache too." | src/cachegate/gate.py:168 | tests/test_gate.py, a script that two runs 25 hours apart cannot tell apart
