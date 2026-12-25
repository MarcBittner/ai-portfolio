# Claims

- "Attacks are run, not described." | src/form_platform_vuln_fix_desk/probes.py:118 | pressed Work it on VULN-104: both forged callbacks returned document signed
- "Only the listed requests are tried." | src/form_platform_vuln_fix_desk/probes.py:115 | read the four probe functions
- "The proposed webhook fix passes them but does not pin the checked address for the send, so a DNS answer that changes could get past it." | src/form_platform_vuln_fix_desk/after/webhooks.py:21 | read: the address is resolved for the check, then the URL is posted
- "The gate checks three things before approval." | src/form_platform_vuln_fix_desk/core.py:88 | Quick patch then Approve was refused with two gate failures; Proposed fix was approved
- "Turning scanner rules off leaves the attacks in place." | src/form_platform_vuln_fix_desk/core.py:86 | test_turning_the_scanner_off_does_not_open_the_gate and test_gate_lets_only_the_real_fix_through passed
- "With all rules off, the quick patches are still refused." | tests/test_desk.py:21 | ./run.sh test: 13 passed
- "A suppression expires." | src/form_platform_vuln_fix_desk/scanner.py:92 | reason "x" in the page showed "give a reason of at least 15 characters" and did not suppress; test_suppression_needs_reason_and_live_expiry
- "The scanner is small and its errors are shown." | src/form_platform_vuln_fix_desk/core.py:112 | page showed 6 caught, 1 false alarms, 0 missed on 12 snippets; a query built in a variable scanned clean; block level medium showed the fix blocked on SEC001
- "Four findings ordered by a score of severity, who can exploit it and what is at risk, with owner and due time" | src/form_platform_vuln_fix_desk/core.py:52 | queue showed VULN-104, 101, 102, 103

## Not run

- Live address: refused by this session's network. Steps 1 to 5 were run in a local browser.

## Pictures

Pending.

## Unsure

None.
