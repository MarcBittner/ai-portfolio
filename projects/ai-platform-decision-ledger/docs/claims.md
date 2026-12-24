# Claims: ai-platform-decision-ledger

Run on a local copy with the printed commands (7 tests passed) and a Chromium walk of the page.

- "A fast option that is hard to undo has to win on the blended score." | src/ledger/core.py:85 | First decision: gateway at weight 0.4, 0.5 and 1; the direct option at 0 and 0.3. In 200,000 random decisions, a hard-to-undo fast option was not picked once without the best blended score
- "A fast option that is easy to undo goes first." | src/ledger/core.py:81 | Second decision: nightly rebuild at weight 0, 0.5 and 1. With its reversibility set to 2 it lost. The random run found no exception inside the 2 point gap
- "Spare replicas are added until the target is met." | src/ledger/core.py:134 | 21 replicas plus 3 spares give 0.999909 against a target of 0.999; with 2 spares it is 0.9985
- "The load goes from 21 replicas to 42, and the spares from 3 to 4." | src/ledger/core.py:121 | Page: "21 replicas ... plus 3 spare", then "42 replicas ... plus 4 spare"
- "the sum overflows at very large fleets, at about 500 replicas with the default settings." | src/ledger/core.py:125 | Searched for the edge: 514 replicas worked, 515 raised an overflow error. On the page, 3000 requests a second gave no output
- "Move **Weight on long-term fit** down to 0.3 and press the button again." | src/ledger/ui.py:17 | At 0.3 the page recommended "Call vendor SDKs directly"; at 0.4 the gateway
- "This tool scores the options on speed now and on long-term fit, recommends one with a reason, and writes it up as text to copy." | src/ledger/core.py:159 | Read: the record is returned as text and shown on the page; nothing saves it
- "The scores, the pick, the reason and the replica counts as text to copy" | src/ledger/core.py:159 | Printed the record: it holds all four, with the context, the revisit list and the error budget
- "The record repeats the scores, the replica counts and the error budget from the screen." | src/ledger/api.py:40 | Compared the table and the record text on the page: same scores, replicas and error budget
- "It leaves out the weight, the five raw scores, the load, the target, the growth table and whether the target is met." | src/ledger/core.py:174 | Printed the record at the default settings and at 400 requests a second: none of these is in it. Read against src/ledger/ui.py:47
- "When 40 spares are not enough, the screen says 'target NOT met' while the record still says 'to hold the SLO'." | src/ledger/core.py:174 | 400 requests a second, availability 0.7, target 0.9999: target not met, record "206 replicas for load plus 40 spare to hold the SLO". With the default settings the target is met with 3 spares

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
