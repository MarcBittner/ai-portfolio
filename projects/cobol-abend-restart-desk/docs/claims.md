# Claims and where they are proved

- "| Batch programs | COBOL, GnuCOBOL 3.2 in IBM mode, indexed account file, copybooks |" | cobol/build.sh:8 | `cobc --version` in the test image prints "cobc (GnuCOBOL) 3.2.0"
- "record 13 has spaces where a packed amount belongs" | tests/test_desk.py:15 | the test runs the released program on the sample
- "The job ends normally, yet account 100148 is 500.00 short: payments 11 and 12 were posted twice." | tests/test_desk.py:50 | by hand: payments 11 and 12 are 458.00 and 42.00, together 500.00
- "Runs one of 12 combinations of program, start and account file, and lists the wrong accounts" | src/restartdesk/main.py:26 | 2 programs, 2 starts and 3 account files; all 12 were pressed in a browser
- "The changed program returns code 4 with the same message for a safe restart and for one that posts payments twice." | tests/test_desk.py:40 | six restarts of the changed program on the sample give the same code and message
- "The trailer total suggests that the blank amount was 80.00." | tests/test_desk.py:40 | by hand: the trailer 3289.25 less the 23 good payments, 3209.25
- "The desk refuses to write one when an account would be wrong, when a payment is posted twice or missed, or when the two programs differ on good payments." | src/restartdesk/desk.py:173 | tests for a wrong account and for a payment and its reversal posted twice; the comparison is also made to fail in a test
