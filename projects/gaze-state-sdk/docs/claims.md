# Claims checked for README.md

- "A doubtful window gets a reason and no state." | cpp/gaze.cpp:53 | browser: webcam 0 of 5 reported, blinks 3 of 5
- "A hole in a recording also reads as a low sample rate." | cpp/gaze.cpp:53 | run() on samples with a gap of 8 seconds: the empty windows read "sample rate too low"
- "Two versions of the signal code run side by side." | src/gazestate/api.py:52 | browser: "Both give identical results" on all five recordings; pytest compares them
- "Sending samples needs a token with the right scope." | src/gazestate/api.py:32 | browser: 403, 200 and 401 for the three clients; pytest posts a forged token
- "Some broken input is turned down." | cpp/bindings.cpp:30 | pytest: equal timestamps, a NaN position and a very long recording raise
- "The limit: under 1.8 seconds of samples gives no window at all." | cpp/gaze.cpp:82 | run() with two samples returned no windows
- "It answers \"HTTP 200\" with 240 samples accepted." | src/gazestate/static/index.html:125 | browser: 240 samples accepted
- "Otherwise 11 or more saccades in a window read as visual search, and the rest as reading-like." | cpp/gaze.cpp:61 | read: saccades / 2 s >= 5.5 is 11 or more

## Not run

- The live address: this session's network refuses hosts of that kind, so the steps were run on a local server.
- The `/docs` page in a browser: it loads its viewer from a public CDN.

## Pictures

pending

## Unsure

none
