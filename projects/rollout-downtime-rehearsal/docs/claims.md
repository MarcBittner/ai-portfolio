# Claims in the README and what backs them

- "It only changes the image, yet at 08:00 it drops 102,472 requests: Git says 4 replicas, the autoscaler runs 13, and the sync stops nine of them." | tests/test_api.py:33 | pytest; by hand: 1,400 / (160 x 0.7) = 12.5, so 13 pods, and 13 - 4 = 9
- "The loss falls to 12,813." | tests/test_api.py:34 | pytest, and the button pressed in a browser
- "7,000 still fail." | tests/test_api.py:36 | pytest; by hand: 13 pods in the endpoints all the time, each old one deaf for 5 s, 1,400 x 5
- "210 fail, within the limit of 300." | tests/test_api.py:37 | pytest; by hand: 42 requests/s x 5 s
- "The next deploy drops nothing in the rush hour." | tests/test_api.py:38 | pytest, and the button pressed in a browser
- "A bad version costs 40,320 requests before the rollback." | tests/test_api.py:40 | pytest, and the button pressed in a browser
- "makes the rollout wait for the alert: 8,400." | tests/test_api.py:41 | pytest; by hand: 1,400 x 4/17 x 30% x 85 s
- "Rehearses the 24 hours of a day and marks the ones where the change fits" | src/rehearsal/main.py:121 | 24 marks counted on the page, two of them opened
- "drove Kubernetes 1.32 through 17 rollouts, one event at a time." | tests/fixtures/controller_trace.json:2 | pytest replays the 17 recorded traces; the recording itself was not repeated in the review
- "It cannot help the first deploy, so it says that the hour is what is left." | tests/test_advise.py:51 | pytest; the old pods lose 7,000 requests with every fix applied
- "The result is parsed again and refused unless it equals the old manifest plus the edit." | src/rehearsal/yamledit.py:129 | pytest on awkward layouts and on an edit that cannot be placed
- "A rehearsal that needs more than 15 seconds is refused with a reason." | src/rehearsal/main.py:24 | pytest; 60 pods replaced one by one on half a CPU answered 422 after 15.0 s
