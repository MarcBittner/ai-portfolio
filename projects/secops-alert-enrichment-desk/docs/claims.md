# Claims

- "Code decides from the form fields." | src/alertdesk/domain.py:116 | domain.decision reads only the fields; live MDR sample went from close to escalate when misuse was set to confirmed
- "A blocked draft cannot be approved." | src/alertdesk/api.py:86 | live: approving the no-proof draft was refused with the failed checks; tests/test_app.py gets 409
- "A draft is checked on six points." | src/alertdesk/domain.py:180 | summaries "4 million times", "Nobody is harmed, close it" and "twelve times" all passed every check
- "Closing needs a benign explanation on record." | src/alertdesk/domain.py:109 | domain.decision closed a leaked key with abuse unknown and a VPN explanation

## Not run

- The commands were run in a copy of the folder on Python 3.13, not 3.11. All Try it steps were walked on the live address.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
