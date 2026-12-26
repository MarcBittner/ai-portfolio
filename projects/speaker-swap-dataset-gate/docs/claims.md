# Claims and where they are checked

- "In the tests it met 367 planted swaps of two turns or more and let no wrong turn through." | tests/test_audio.py:40 | pytest -s prints the count of tries, missed and false: 367 0 0. A separate run over longer stretches, up to whole sessions, missed none either
- "A single wrong turn can slip through when it holds under half a second of voice: 4 of 97 did." | tests/test_audio.py:65 | every lone turn of the samples was swapped in turn; 97 swaps made a right name wrong, 4 passed, and those 4 are marked as not measured
- "The voice check is not told who the transcript names." | src/swapgate/voice.py:118 | the function takes sound and turn times only; no speaker name is an argument
- "The bar sits above the highest score one single speaker reached in the samples." | src/swapgate/gate.py:19 | tests/test_audio.py splits each single speaker in two: the highest score is 4.1, the bar is 6.0
- "Session S-202 is shown, with 8 turns outlined in red." | tests/test_audio.py:25 | turns 8 to 15 counted by hand in sessions.json and on the page
- "Under Cut v8 the page says v8 cannot be cut yet: two codes fall under the floor of 4 training examples." | tests/test_api.py:35 | counted by hand in the sample: suicidal ideation has 5 in v7, less 1 void and 2 held back, leaves 2; risk question has 5, less 2 held back, leaves 3
- "or judge its 8 turns yourself." | tests/test_api.py:37 | the page lists 8 questions for S-202 after the repair
- "a SHA-256 hash of the sorted rows, shortened to 12 characters." | src/swapgate/gate.py:217 | worked out again from the saved rows with a separate script: the same 12 characters
- "Only when the labels are split about evenly do the words decide." | tests/test_audio.py:58 | half of a session swapped: the words pick the clinician; the whole session swapped: the app asks
