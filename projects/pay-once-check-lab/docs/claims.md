# What backs the README

- "20 presses on the two deposit buttons at once." | src/payonce/api.py:55 | opened the page: 20 presses, $25,000.00 against $1,250.00, which is 20 x $1,250.00
- "If you wait about a minute, the recovery job does this for you." | src/payonce/api.py:20 | lost an answer in a browser and waited 66 seconds: the page said the recovery job had asked and the books agreed
- "Runs one of five attacks on two versions of the code and compares money, books and messages" | tests/test_claims.py:168 | pytest runs each of the five attacks on both versions
- "A partial unique index allows one live row per check, so the database picks the winner." | src/payonce/schema.sql:25 | pytest inserts a second live row and gets a unique violation; two server processes on one database, 20 checks with 20 deposits each, paid each check once
- "It cannot see a payment made outside it." | src/payonce/schema.sql:25 | read the index: it covers rows of `claims` in this database and nothing else
- "A payment without an answer becomes `unknown` and still holds the check." | tests/test_claims.py:62 | pytest tries a bank transfer, a void and a paper copy after a lost answer: each is refused
- "Books are written in the same transaction that ends the claim." | src/payonce/claims.py:116 | pytest runs ten recoveries at once: the books hold one payment
- "If it sent the check's own id as the reference, it would pass three of the five attacks." | tests/test_claims.py:179 | pytest runs the five attacks with that reference: presses, lost answer and crash pass, void and paper do not
- "the 40 presses at most come from threads in one server process, and attacks run one at a time." | src/payonce/api.py:55 | ran 40 presses in a browser, 99 is refused; four visitors at once each got a result
- "20 deposits at once, void against deposit, cancel against cash, and many recoveries at once, each checked in the bank and in the books." | tests/test_claims.py:50 | pytest
