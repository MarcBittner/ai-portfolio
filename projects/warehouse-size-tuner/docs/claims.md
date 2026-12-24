# Claims

Run on a local copy with `uvicorn whtune.api:app`, a stand-in model gateway and a headless browser.

- "LARGE with a 600 second suspend becomes SMALL with 300." | src/whtune/tuner.py:38 | pressed Replay and tune
- "Every query run again at five sizes and a few suspend times" | src/whtune/tuner.py:21 | read grid()
- "Each is refused with a reason." | src/whtune/cases.py:3 | pressed the four buttons
- "A model's setting is replayed too." | src/whtune/tuner.py:105 | stand-in proposed xsmall; rejected by the replay
- "A change has to save credits." | src/whtune/replay.py:68 | read check()
- "Odd settings are refused." | src/whtune/replay.py:53 | pressed bad proposals; read validate()
- "A rejected proposal falls back." | src/whtune/tuner.py:116 | stand-in proposal rejected; tuner answer shown
- "The rollout is a plan." | src/whtune/tuner.py:72 | read rollout(); nothing executes it
- "A reply with no text can fail the whole request." | src/whtune/tuner.py:56 | stand-in replied null content; HTTP 500
- "720 dashboard queries, 26 analyst queries and 36 nightly jobs." | src/whtune/history.py:39 | pages showed 720 and 26; eval rejected for 36
- "a query that arrives while suspended pays 1.5 seconds" | src/whtune/replay.py:11 | read constants
- "a query that needs more memory than the size gives runs 2.5 times longer in the replay" | src/whtune/history.py:71 | read exec_seconds

## Not run

- Live address: this session's network does not allow it. All Try it steps were done on a local copy.
- A real model: none was available.

## Pictures

Pending.

## Unsure

None.
