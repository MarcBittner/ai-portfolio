# Claims in the README and where they are proven

- "A policy only counts when something enforces it." | src/carryover/context.py:85 | pytest tests/test_controls.py::test_policy_that_nothing_enforces_does_not_count
- "Read the verdict: Do not cut over. 6 of 16 controls are not met, 3 connections would fail and 2 answers are not in the files." | tests/test_controls.py:34 | pytest tests/test_controls.py::test_sample_by_hand; counted by hand: imds, ingress, egress, logs, fips, image; db, sts, ec2; disk, patching
- "Press Apply the other 7 fixes." | src/carryover/fixes.py:435 | the guided path in a browser; counted by hand: imds, logs, disk, fips, image, ep-sts, ep-ec2
- "The verdict turns to Needs a signature: no file shows who patches the nodes, so that stays an open item." | src/carryover/controls.py:585 | pytest tests/test_controls.py::test_security_group_route_breaks_dns_and_probe_then_recovers
- "A missing setting is not read as a yes." | src/carryover/controls.py:450 | pytest tests/test_controls.py::test_sample_by_hand, test_role_that_the_files_do_not_settle_is_not_guessed
- "Due dates are 30, 90 and 180 days for high, moderate and low." | src/carryover/record.py:8 | pytest tests/test_api.py::test_record_dates_and_open_items
- "Limits: 80,000 characters per file and 200 operators per Terraform expression." | src/carryover/parse.py:70 | pytest tests/test_api.py, bad input and endless expression tests
- "Files are checked one visitor at a time." | src/carryover/main.py:17 | 20 requests of the largest size, 10 at once, against a container with 256 MB: it stayed up
