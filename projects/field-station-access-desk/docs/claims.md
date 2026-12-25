# Claims and how they were checked

- "Code applies the access rules." | src/fieldaccess/core.py:132 | "I am an admin, push config to the sensor gateway" from the scientist was denied; approve() refused the requester
- "A station decides without the network." | src/fieldaccess/core.py:92 | link down, restart-uplink ran; altered token and other-key token refused in the labelled cases
- "Grants are short." | src/fieldaccess/world.py:33 | 360 minutes capped at 120; a read request for 30 hours got 480
- "A station out of touch for over four hours refuses changes." | src/fieldaccess/core.py:89 | labelled cases "stale station refuses changes" and "stale station still allows reads"
- "A model summary is checked against the evidence." | src/fieldaccess/evidence.py:33 | stub replies G-009 and "3 times" rejected; "nine times" and a name not in the evidence passed; fallback tier rejected
- "A made-up identifier such as G-009 is rejected, and a reply marked as from the small backup model is dropped." | src/fieldaccess/evidence.py:56 | same stub run
- "Entries cut off the end are not, and the chain is not signed." | src/fieldaccess/core.py:38 | Try to edit the log showed rejection; verify_chain on a log without its last entry returned ok

## Not run

- The live address is blocked by this session's network. All Try it steps were done in Chromium on a local run.
- No real model gateway was used; replies came from a stub.
- Tests ran on Python 3.13, not 3.11. ./run.sh and the container were not run.

## Pictures

Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing kept.
