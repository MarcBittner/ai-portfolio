# What each claim in the README rests on

- "All 5 waiting payments are in a block, but the ledger still reads 3." | src/test/java/rescue/DeskTest.java:118 | gradle test; pressed in Chromium on the built container: on chain 8, ledger 3
- "It is refused." | src/test/java/rescue/DeskTest.java:103 | gradle test; pressed in Chromium: 409 and the reason
- "Press **Show what would happen**: the node plays the second payment and counts 2 payments, 36,000 DUSD instead of 18,000." | src/test/java/rescue/DeskTest.java:110 | gradle test; by hand 2 x 18,000 = 36,000
- "**Payments on chain** and **Booked in the ledger** both read 8, and **Paid twice** reads 0." | src/test/java/rescue/DeskTest.java:118 | gradle test; by hand 3 + 5 = 8
- "Judges four moves for one withdrawal, with the reason" | src/main/java/rescue/Rules.java:26 | counted: send again, speed up, send same bytes, cancel
- "Judges a pasted list by the same rules, and marks the moves that would pay twice" | src/test/java/rescue/QueueCheckTest.java:74 | gradle test; the check marked Speed up as safe here before this test was written
- "**"Not found" does not mean dead.**" | src/test/java/rescue/RulesTest.java:30 | gradle test; the rehearsal mines bytes that the node had dropped
- "**Send again** opens only when another transaction has used the nonce and is final, which means as many blocks deep as you set." | src/test/java/rescue/DeskTest.java:153 | gradle test: refused at 1 of 3 blocks, allowed at 3, and the old bytes then get "nonce too low"
- "A partial unique index refuses a second nonce while the first can still pay or has paid." | src/test/java/rescue/DeskTest.java:206 | gradle test: two inserts past the code, both refused
- "A signature is committed first, then sent." | src/test/java/rescue/DeskTest.java:220 | gradle test with a lost answer and a worker stopped after signing
- "It gets a nonce, a kind and a fee, and reads payee and amount from the record." | src/main/java/rescue/Signer.java:53 | gradle test: unknown nonce and a fee above the ceiling are refused
- "It books on the `paid` event, once per withdrawal, even if the event is delivered twice." | src/test/java/rescue/DeskTest.java:234 | gradle test: every event published again, ledger still 3
- "a replacement raises both fees by at least 10%, up to your ceiling." | src/test/java/rescue/RulesTest.java:57 | gradle test
- "An outdated press gets 409, also after a reset." | src/test/java/rescue/DeskTest.java:305 | gradle test; two browsers and a restarted container
- "Visitors share the desk, and the sample comes back after 20 minutes without one." | src/test/java/rescue/DeskTest.java:316 | gradle test with the last use set back in time, not by waiting
