# Claims, for the reviewer

- "Within one run, a repeat submission returns the first payment." | src/payout_desk/engine.py:49 | live app: keys on 21 blocked, keys off 42 payments; tests/test_core.py
- "A recipient who fails the identity check is held." | src/payout_desk/engine.py:85 | live app: 3 held, not in the payments table
- "A payment gets three attempts at most." | src/payout_desk/engine.py:58 | read in code; tests/test_core.py
- "With timeouts on, each fifth one times out on the first try." | src/payout_desk/engine.py:8 | read in code; live app counts

- "The page reports $6,187.50 paid twice." | src/payout_desk/engine.py:105 | live app with Idempotency keys on unticked: "Paid twice: $6,187.50."

## Not run

None of the Try it steps. All were done on the live address with a browser.
The install, tests and server were run on a copy of the folder.
The check ran with --no-net: github.com pages answer 403 from this session.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing kept that was not tried or read in the code.
