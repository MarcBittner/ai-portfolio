# Claims in the README

- "A read below 85% of its ceiling, or above 102%, blocks the signature and names no partner." | src/pathdesk/rules.py:383 | tests/test_rules.py: test_slow_result_the_capture_cannot_explain_blames_nobody, test_result_above_the_ceiling_is_called_out
- "The app takes fixes out again as long as the promise still holds, starting with the slowest partner." | src/pathdesk/rules.py:410 | tests/test_rules.py: test_no_fix_in_the_plan_can_be_dropped, test_cheaper_partner_is_asked_when_either_fix_would_do
- "Without root, `lspci` hides the switch settings, and the app then says so and refuses to sign." | src/pathdesk/parse.py:252 | tests/test_rules.py: test_lspci_without_root_does_not_count_as_acs_off
- "Each line of the change log is compared with the boot time and with the fault itself." | src/pathdesk/report.py:75 | tests/test_rules.py: lost at reboot, did not take, not proven, replaced
- "PCIe speed and width, packet headers and packet loss give GB/s per layer, and GPUs share a layer equally." | src/pathdesk/rules.py:15 | tests/test_rules.py: sums worked out on paper in the comments

## Not run
- The Docker build: no Docker daemon on the machine that built this. The server was started with the same command on Python 3.11.
- The playbook on a real GPU node. It passes the syntax check of ansible-playbook.
