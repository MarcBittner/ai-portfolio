# Claims

- "A user keeps the same bucket." | src/rolloutconsole/flags.py:14 | bucket of user-1 is 4 at 10% and at 100%
- "A slow assistant halts itself." | src/rolloutconsole/flags.py:92 | browser: fifth answer with 2000 ms gave the halt
- "The question is redacted before a model sees it." | src/rolloutconsole/assistant.py:27 | asked with an email, a phone and a dotted card number: card passed
- "An answer is labelled with where it came from." | src/rolloutconsole/assistant.py:30 | browser: offline answer (no model configured)
- "A schema change is checked for breaks." | src/rolloutconsole/contract.py:17 | browser check; union member removal and default change reported nothing
- "Go back to the app and ask four more times. At the fifth answer the guardrail halts the assistant and its card closes." | src/rolloutconsole/flags.py:92 | browser: halted at fifth answer
- "A hash of the flag name and user id picks a bucket, so raising the share adds users without removing them." | src/rolloutconsole/flags.py:14 | read
- "Once 5 answers are logged, it halts when the 95th percentile of the last 20 passes 1,500 ms." | src/rolloutconsole/flags.py:88 | read; guardrail panel
- "Three text patterns replace common forms of email addresses, card-like digit runs and North American style phone numbers." | src/rolloutconsole/guard.py:6 | asked with samples
- "Limit: below 20 answers one slow answer is enough, and it stays halted until the kill switch is turned off, or the demo is reset or restarted." | src/rolloutconsole/flags.py:24 | read p95 index
- "the 2 s delay is added to the measured time; nothing actually waits." | src/rolloutconsole/assistant.py:36 | read; answers returned at once with 2000 ms shown
- "Delay: the 2 s delay is added to the measured time; nothing actually waits." | src/rolloutconsole/assistant.py:36 | read; answers returned at once with 2000 ms shown

## Not run

- The live address: this session's network refuses the host. Steps were run on a local server with a headless browser.
- No real model was called.

## Pictures

pending

## Unsure

none
