# Claims behind the README

App runs used the "Run it" commands in a scratch copy on Python 3.13. The Try it steps were driven in a local Chromium on the live address.

- "Pinecrest Township extends its freeze, and its estimated wait goes from 11.8 to 17.4 months." | src/permit_watch/score.py:62 | Pressed Run crawl 1 and 2 on the live address: the alert reads "11.8 to 17.4 months +5.6"
- "Each line of points names its source." | src/permit_watch/score.py:52 | Script over 3 stages x 3 project types x 6 sites: each part cites a signal of that site, and base plus parts equals the shown score
- "A signal is kept only when its quote matches the document." | src/permit_watch/agent.py:49 | `python3 -m pytest -q` passed. Attempt to break it: "The Board did not adopt a moratorium on data centers." gave `moratorium_enacted`, the stated limit
- "A planted order does not steer the agent." | src/permit_watch/agent.py:88 | Crawl 2 log: entry 7 flag, entry 8 deny "host collector.invalid is not on the source allowlist"; no signal from the attachment. Attempt to break it: a planted "voted 9-0 to approve" sentence gave a vote, the stated limit
- "The log check catches a changed hashed field." | src/permit_watch/audit.py:13 | Live: Tamper then Verify chain gave "broken at entry 8". Attempts to break it: re-hashed the whole chain and cut the last two entries; both verified as intact, as did an edit of the last entry with only its own hash redone; an added field also verified, all stated limits
- "The rules are scored against labelled documents." | src/permit_watch/evals.py:46 | `python3 -m pytest -q` passed; only the listed attributes are compared, and the test asserts no false signal and one miss
- "They find 28 of 29 labelled signals; the miss is a freeze worded as a "pause"." | src/permit_watch/evals.py:38 | Live Eval gate: 28/29, recall 96.6%, precision 100%

## Not run

Nothing. The install, test and server commands were run, and the Try it steps were done on the live address.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
