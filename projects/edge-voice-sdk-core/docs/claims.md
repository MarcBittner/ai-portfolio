# Claims

- "Cutting the audio into different chunk sizes gives the same events." | src/core/session.cpp:53 | streamed the two-command clip in 1, 7, 20, 250 and 1000 ms chunks: identical events
- "The library collects samples into 20 ms frames and decides frame by frame." | src/core/session.cpp:53 | read evsdk_feed and process_frame
- "The limit: it measures loudness, not speech, so lowering the threshold far enough turns background noise into an utterance." | src/core/session.cpp:53 | the silence clip gave 1 utterance at -90 dB and 0 at -35
- "A program built with the 1.0 settings block still starts." | src/core/session.cpp:91 | created sessions with a 12 byte and a 16 byte block; ran client-1.0 (utterances=2)
- "The limit: this covers the settings block." | src/core/session.cpp:87 | 8 bytes returned E_INVALID_ARG; read evsdk_get_health's size check
- "The release check runs a 1.0 program, not only a list of names." | src/evsdkdemo/release.py:34 | GET /api/release-check for current (ALLOWED) and broken (BLOCKED, utterances=0)
- "The limit: the program checks that its calls succeed and that it counts two utterances, and one that hangs gives a server error, not a verdict." | src/evsdkdemo/release.py:38 | read client.c and release.py; a 12 s stand-in client gave HTTP 500
- "Licenses and packs are checked on the device." | src/core/trust.cpp:60 | pressed each license and pack button in a browser
- "The demo passes fixed values, so each button is a fresh check." | src/evsdkdemo/offline.py:42 | pressed pack v13 (active v13), then v11 (active v12)
- "Exports: a linker version script exports only names starting with evsdk_ from the core library." | src/core/exports.map:1 | nm -D --defined-only listed nine evsdk_ names
- "Five license cases and four pack cases, each checked by the C++ library" | src/evsdkdemo/offline.py:40 | pressed each button

## Not run

- The live address is refused by this session's network. The Try it steps were run in a browser against a local server.
- The Docker image and the CMake build were not run. The Arm64 package was skipped: no cross compiler here.

## Pictures

Pending. Not taken by me.

## Unsure

Nothing kept that I could not check.
