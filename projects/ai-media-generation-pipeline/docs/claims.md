# Claims behind the README

App runs used the "Run it" commands on Python 3.13, driven in a local Chromium. Model runs used a local stand-in gateway with fixed replies.

- "The model suggests shots, and code corrects them." | src/mediagen/planner.py:90 | Stand-in reply with 99 seconds and size "huge": notes "seconds 99 -> 8" and "size 'huge' -> medium". Attempt to break it: a spaceship reply for a street scene was accepted, which is the stated limit
- "A test reply with a 99 second shot and a "huge" size became 8 seconds and "medium", with a note on the plan." | src/mediagen/planner.py:90 | Same run
- "Making shots waits for a person to approve the plan." | src/mediagen/service.py:222 | Planned without approving: no job. Studio B, 40 cent budget, plan of 84 cents: HTTP 402
- "Pressing **Regenerate** on several shots at once went past the budget in a test: 48 cents spent of 40." | src/mediagen/service.py:288 | Studio B, four shots of 4 cents, regenerated together twice: 16, 32, then 48 cents spent
- "Known bad requests are refused before a model sees them." | src/mediagen/planner.py:65 | Guided request: HTTP 422. A model line with "deepfake" was dropped. Attempts to break it: the two quoted requests were planned, which is the stated limit
- "A backup result is labelled as one." | src/mediagen/pipeline.py:166 | Took the video service down in the page: three shots by the image service, each marked degraded, breaker "open"
- "After three failures in a row, the app stops calling a service for a while and sends its shots to the backup." | src/mediagen/pipeline.py:14 | Same run
- "Limit: if the backup is down too, the shot fails and costs nothing." | src/mediagen/evals.py:127 | Eval scenario "all providers down": 63 failed, 0 spent
- "Approving a plan twice does not pay twice." | src/mediagen/store.py:19 | Six approvals sent at once from six threads: one queued two jobs, five queued none
- "**Quality test:** on 21 shots labelled by hand, the word rules got the size right for 85.7% and the camera move for 100%." | src/mediagen/evals.py:62 | Opened the Eval tab: 85.7% and 100.0%

## Not run

- The live address: this network refuses outside hosts. The Try it steps were done on a local run instead.
- A real language model: a stand-in gateway with fixed replies was used.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
