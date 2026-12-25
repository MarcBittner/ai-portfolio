# Claims, for the reviewer

- "A change that locks out an emergency admin account is blocked." | src/itgd/blast.py:33 | live app: push-only change blocked, bg1 and bg2 listed
- "**Change gate:** if no emergency account is hit, a lockout of more than 10% of active accounts, rounded to one decimal, means the change is staged." | src/itgd/blast.py:35 | read in code; live app: 7 of 15 and 4 of 15 staged, 0 of 15 allowed
- "**Eval:** 16 drift snapshots, 15 token samples, 4 lifecycle events and 4 gate verdicts." | src/itgd/evaluation.py:32 | python -m itgd.evaluation; live Eval tab

- "Open **Change gate** and press **Require phishing-resistant sign-in (WebAuthn only) for every app**: 7 of 15 accounts would be locked out." | src/itgd/blast.py:35 | live app, WebAuthn-only change: 7 of 15 accounts (46.7%)

## Not run

None of the Try it steps. All were done on the live address with a browser.
The push-only change and both blocked requests were run there too.
The install, tests, eval and server were run on a copy of the folder.
The check ran with --no-net: github.com pages answer 403 from this session.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing kept that was not tried or read in the code.
