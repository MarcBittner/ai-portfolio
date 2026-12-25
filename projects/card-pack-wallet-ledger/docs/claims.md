# Claims in the README

- "The model names an action and code computes the money." | src/pack_wallet/recon.py:155 | read approve(): the posted lines come from the break, never from the model reply
- "The amounts and journal lines come from code: the mismatch and, for a chargeback, the wallet balance." | src/pack_wallet/recon.py:97 | stand-in reply whose reason asked for $5,000 on the missing deposit posted $35.00 lines
- "The model's reason is shown, cut at 240 characters, and is not checked." | src/pack_wallet/recon.py:123 | stand-in reason of 300 characters came back as 240
- "A rejected action's reason is replaced." | src/pack_wallet/recon.py:142 | read propose()
- "An action that does not fit the mismatch is rejected." | src/pack_wallet/recon.py:136 | stand-in model and live page: post_missing_deposit on the injected memo was rejected
- "Code already knows the right action for each type." | src/pack_wallet/recon.py:136 | read EXPECTED and the comparison
- "The rejected action's name is shown, cut at 40 characters, and fixed rules take over." | src/pack_wallet/recon.py:141 | read propose()
- "A request resent with the same key is not posted twice while its session lasts." | src/pack_wallet/ledger.py:87 | same deposit key twice: second reply said replayed, one entry; after 100 other sessions the key posted again
- "A refused request is not stored, so a retry of it is tried again." | src/pack_wallet/ledger.py:87 | read _once(): a refusal rolls back before the key is inserted
- "Approving a fix twice does not post it twice." | src/pack_wallet/recon.py:157 | second approve answered replayed with nothing posted
- "Two buyers cannot spend the same dollar." | src/pack_wallet/ledger.py:79 | 20 buys at once on the live page: sold 4, refused 16, wallet not below zero; tests/test_ledger.py
- "Triggers refuse an update or delete on ledger entries." | src/pack_wallet/ledger.py:38 | pytest test_entries_are_append_only passed; INSERT OR REPLACE changed a row
- "Five seeded mismatches: four have a fix to approve, one is held for a person" | src/pack_wallet/recon.py:65 | live page: five open, approve leaves the unverified request without a button
- "The server keeps the 100 most recently used sessions." | src/pack_wallet/api.py:20 | read world()
- "The amount field is at most $1,000; failure buttons can move more." | src/pack_wallet/api.py:44 | read Action.cents (le=100_000) and attacks.py
- "Some badly shaped model replies cause a server error." | src/pack_wallet/llm.py:69 | stand-in reply {"choices":[]} gave HTTP 500
- "The server can post a fix from an approve request even if no proposal was asked for." | src/pack_wallet/recon.py:155 | approved the chargeback without asking for a proposal: posted

## Not run

- The Run it commands were run in a copy of the project folder outside the repository, with PORT=8044.
- `docker build`: the README prints no Docker command.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
