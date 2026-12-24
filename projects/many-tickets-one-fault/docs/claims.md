# Where each claim is checked

- "The first screen says "13 tickets come from 5 network faults."" | tests/test_triage.py:31 | 6 + 3 + 2 + 1 + 1 tickets counted by hand from `tickets.csv`, plus 2 desk jobs, make 15
- "The path of one desk stops at the uplink, and line 44 of `core-sw1.log` proves it." | src/faultdesk/sample/core-sw1.log:44 | opened the line from the link on the fault page
- "The answer is "Do not type this": 10 desks come back, but 8 phones and 2 printers stop, and the switch itself goes out of reach." | tests/test_triage.py:49 | desks, phones and printers on IDF2-SW1 counted by hand in `inventory.csv`; its management address is on VLAN 99, which the line drops
- "Four faults are left, and six tickets now say **Answer it**." | tests/test_triage.py:57 | pressed through in a browser against the container
- "Scanning works again, but the printers could reach the domain controller and the internet, so it is refused." | tests/test_triage.py:79 | both paths are deny lines in `checks.csv`
- "**A command the app does not know stops the rehearsal.**" | tests/test_triage.py:180 | also tried: absurd lengths, odd digits, an empty box, `erase startup-config`
- "**Limits:** 2 MB per request, 3,000 rows per list and 500 characters per log line." | tests/test_api.py:38 | a request of 2.1 MB gets a plain refusal; a longer log line is named by file and line
- "There is no database and no AI model." | pyproject.toml:9 | read the dependencies and searched the code for outgoing calls
- "The app never connects to a device." | src/faultdesk/main.py:1 | searched the server for sockets, subprocesses and HTTP clients: none
- "**Privacy:** the server stores nothing." | src/faultdesk/main.py:1 | stopped and started the container in the middle of a case; the browser still held it
