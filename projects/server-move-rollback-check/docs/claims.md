# Claims in the README

- "Read the red box: NO GO, 4 things stop this move." | tests/test_check.py:32 | pytest, and read on the page in Chromium
- "It runs on 31 January, 8 days after the old server is switched off." | tests/test_check.py:48 | 23 to 31 January by hand; pytest
- "The way back ends at 01:30, and the window at 01:00." | tests/test_clock.py:16 | 22:00 + 145 min = 00:25; DNS back 00:30; 60 min of caches = 01:30
- "The old server is now back at 00:40, and the verdict changes to GO, with two things to check by hand." | tests/test_clock.py:24 | 00:25 + 5 + 5 + 5 = 00:40; the four buttons pressed in Chromium

## Run by hand, not in the test suite
- The firewall rule and the zones line: `terraform validate` with azurerm 4.50.0, valid.
- The smoke test script: PowerShell in a container, with `Test-NetConnection` replaced by a stand-in because it exists on Windows only. Wrong address, closed port and missing name were each reported.
