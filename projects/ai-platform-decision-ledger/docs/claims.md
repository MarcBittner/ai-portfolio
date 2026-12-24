# Claims: ai-platform-decision-ledger

Run on a local copy with the printed commands (7 tests passed) and a Chromium walk of the page.

- "A fast option that is hard to undo has to win on the blended score." | src/ledger/core.py:85 | First decision: gateway at weight 0.4, 0.5 and 1; the direct option at 0 and 0.3. In 200,000 random decisions, a hard-to-undo fast option was not picked once without the best blended score
- "A fast option that is easy to undo goes first." | src/ledger/core.py:81 | Second decision: nightly rebuild at weight 0, 0.5 and 1. With its reversibility set to 2 it lost. The random run found no exception inside the 2 point gap
- "Spare replicas are added until the target is met." | src/ledger/core.py:134 | 21 replicas plus 3 spares give 0.999909 against a target of 0.999; with 2 spares it is 0.9985
- "The record repeats the numbers on the screen." | src/ledger/api.py:40 | Compared the table and the record text on the page: same scores, replicas and error budget
- "The load goes from 21 replicas to 42, and the spares from 3 to 4." | src/ledger/core.py:121 | Page: "21 replicas ... plus 3 spare", then "42 replicas ... plus 4 spare"
- "the sum overflows at very large fleets, at about 500 replicas with the default settings." | src/ledger/core.py:125 | Searched for the edge: 514 replicas worked, 515 raised an overflow error. On the page, 3000 requests a second gave no output
- "Move **Weight on long-term fit** down to 0.3 and press the button again." | src/ledger/ui.py:17 | At 0.3 the page recommended "Call vendor SDKs directly"; at 0.4 the gateway

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
