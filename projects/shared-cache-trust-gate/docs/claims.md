# Claims in the README

- "The cache may now keep all seven." | src/cachegate/gate.py:183 | removed the built_at line in Chromium against the container and ran: seven rows say Yes
- "a full batch needs 5120 MB and the KV cache has 4096 MB" | src/cachegate/sample/change/tests/gateway_test.py:10 | 32768 tokens x 160 kB / 1024 = 5120, by hand and in tests/test_gate.py
- "Before the first line of a script runs, its process gives up the system calls that open files, start programs or reach the network." | src/cachegate/runner.py:49 | tests/escape_check.py in the container, 38 attempts refused
- "If the outputs differ, up to three more runs move one thing at a time." | src/cachegate/gate.py:199 | tests/test_gate.py, four scripts with known causes
- "60 files and 256 kB a side, 12 targets, 5 seconds a run, 25 seconds a check, four checks at once." | src/cachegate/main.py:21 | tests/test_api.py and tests/test_buildfile.py
