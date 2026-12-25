# Claims behind the README

App runs used a copy of the project on Python 3.13 (33 tests passed). "Stand-in" is a local gateway that returns fixed replies. "Live" is the live demo driven in Chromium.

- "Code limits a model's shot settings." | src/mediagen/planner.py:90 | Stand-in reply with 99 seconds and size "huge": 8 seconds, medium. Attempts to break it: length "inf" gave HTTP 500, a spaceship shot was accepted (both in the stated limit)
- "A test reply asking for a 99 second, "huge" shot became 8 seconds and "medium"." | src/mediagen/planner.py:106 | Same run
- "A plan you make waits for Approve & render." | src/mediagen/service.py:222 | Planned without approving: job count stayed the same after 2 seconds
- "In a test, that left a studio at 48 cents spent of 40." | src/mediagen/service.py:295 | Studio B, four shots of 4 cents, approved then regenerated together twice: spent 16, 32, 48
- "A short word list screens the scene before a model sees it." | src/mediagen/planner.py:137 | Two refused scenes (HTTP 422) never reached the stand-in; the two quoted requests did, which is the stated limit
- "A backup result is labelled." | src/mediagen/pipeline.py:166 | Live: step 2, three shots by the image service marked degraded, video breaker "open"
- "Approving one plan again does not queue it again." | src/mediagen/service.py:230 | Six approvals sent at once: queued counts 1, 0, 0, 0, 0, 0
- "**Quality test:** on 21 shots labelled by hand, the word rules got the size right for 85.7% and the camera move for 100%." | src/mediagen/evals.py:62 | `python -m mediagen.evals`: 21 shots, 85.7%, 100.0%
- "`MEDIAGEN_DB` can name a file, but a second start on that file fails." | src/mediagen/store.py:36 | Started twice on one file: second start failed with "table workspaces already exists"

## Not run

- A real language model in a local run: a stand-in was used. The live demo answered one plan with a small fallback model.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
