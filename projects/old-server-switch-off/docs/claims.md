# Where the README's claims are checked

- "The page says no: 21 things stop on Friday 15 January." | tests/test_main.py:13 | the page at 1360 and 390 px, and the list of blocking items counted by script
- "A search for the name DC01 finds 10 of 29 uses." | tests/test_judge.py:122 | the test, and by hand with grep on the sample files: 10 lines with dc01, 16 with 10.20.0.10 of which one is the record of dc01 itself, 1 found by comparing the sign-in server with the device list, 3 by alias. Roles are not uses
- "Office PCs keep the old DNS server until their lease ends, up to 8 days." | tests/test_judge.py:30 | the test; by hand 11 January plus 8 days is 19 January
- "Then things stop that knew only its address, or that still held the old setting." | tests/test_judge.py:30 | the test
- "If a newer export still shows the old server, the mark does not count." | tests/test_judge.py:51 | the test, and step 3 of the guided path. A role is the exception, because the role list still shows a role that has moved
- "**A missing file is never a yes." | tests/test_judge.py:132 | the test; tried with a file left out, an unreadable file and an unreadable later file. The sign-in server export is not needed when the role list shows no such role
- "**The new server is checked too." | tests/test_judge.py:240 | the test
- "**An unlimited lease:** counts as work by hand" | tests/test_judge.py:222 | the test, with the value Windows writes for an unlimited lease
- "The answer and the plan do not show them." | tests/test_judge.py:158 | the test; the browser side is tested in web/src/App.test.tsx
- "Names from files are quoted for PowerShell." | tests/test_judge.py:195 | the test, with straight and curly quotes
- "**Limits:** 3 MB a file, 8 MB together, 2,000 uses." | tests/test_main.py:55 | the test, test_too_much_is_refused, and four requests of 5.9 MB at once in a container with 256 MB
