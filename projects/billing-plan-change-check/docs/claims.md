# Where the README's claims are checked

- "5 settings changed, and 10 of 40 policies break a house rule that they keep today." | tests/test_api.py:17 | pytest, the counts of the sample
- "The customer pays the amount on the paper, and the policy is cancelled over the $87.48 that is left." | tests/test_api.py:51 | $612.00 over invoices 3 to 9 is 87.42 each with 6 cents left, on invoice 3 because the new plan puts them first: $87.48
- "A fault is put on the smallest combination that causes it, so two settings that only do harm together are named together." | tests/test_check.py:46 | pytest, one change is blamed alone and a pair only when neither does it alone
- "A shift of up to $1.00 or 0.05 times is let go." | tests/test_check.py:144 | pytest, $1.00 and 0.04 times are let go, $1.01 and 0.06 times are not
- "That is the value nearest to the new one that breaks no rule for the policies in this list." | tests/test_api.py:44 | pytest, 22 passes and 21 does not
