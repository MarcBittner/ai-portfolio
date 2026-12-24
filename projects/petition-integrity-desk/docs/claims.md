# Claims

Each line quotes the README, names the code behind it, and says what was run against the app or its code.

- "**One person counts once, if the details match.** Name, birth date, address and state become a keyed fingerprint, so capital letters and punctuation do not matter. Spelling does: "12 Oak St" and "12 Oak Street" count as two people." | src/desk/engine.py:74 | Signed the sample twice in the page: refused. Signed again in capitals: refused. Signed with "St" for "Street": counted, which is the limit named.
- "**An outage makes signatures wait.** If the identity check is down, signers held for that reason cannot be approved yet. Suspected takeovers are tested first, so a reviewer can still approve those. Once it is back, a reviewer can approve them, but the desk does not run the check again." | src/desk/engine.py:98 | Took the vendor offline in the page: held, total unchanged, approval refused. Back online: approval worked for a signer with a bad score.
- "**A flood is refused at the door.** After 20 requests in a minute, one network address gets no identity check and adds no entry to the record. The limit is per address, so the same flood from many addresses passes this step." | src/desk/engine.py:113 | Launch night: 280 of 300 flood requests blocked, 219 ledger entries for 499 attempts. 300 signers from 300 addresses: none blocked by the limit.
- "**A changed entry breaks the chain.** Each entry holds the hash of the one before it, and **Verify ledger** recomputes them. Someone who can rewrite the whole record can also rebuild the chain." | src/desk/engine.py:149 | Altered one in the page: "Ledger broken at entry #2". Rebuilt the hashes of the whole list in Python: verify() said intact.
- "**A suspected takeover does not use up the real person's signature.** The owner can still sign. If a reviewer then approves the held one too, that person counts twice." | src/desk/engine.py:123 | Held a takeover, signed as the owner: counted. Approved the held one: the total rose again for the same person.
- "Of 499 attempts, 123 count, 76 wait for a person and 300 are refused." | src/desk/engine.py:219 | Pressed the button on a fresh desk: 499, 123, 76 and 300.
- "Up to eight held signatures to approve or refuse" | src/desk/engine.py:186 | Counted eight rows after launch night with 76 held.
- "After a refused review that person cannot sign again, except in the takeover case." | src/desk/engine.py:124 | Refused a held signature, signed again: "This person has already signed".
- "**Privacy:** names, birth dates, street addresses and emails are not stored or put in the ledger. Fingerprints, device codes and network addresses stay in memory until you press **Start over**, your desk is dropped or the server restarts." | src/desk/engine.py:119 | Read sign(): the signer object is not kept. test_ledger_holds_no_personal_details passes. `devices` and `windows` hold device codes and addresses.

## Not run

- The live address: this session's network refuses it. All five steps were done in Chromium against the app started locally with the printed commands (on another port).
- `pytest -q`: 8 passed.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later by a script.

## Unsure

Nothing left in the README.
