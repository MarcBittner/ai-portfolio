# Claims

Sentences of the README, where the code backs them, and what was run.

- "**The swap** shows 56 disagreements in 1,800 answers." | tests/test_review.py:19 | `pytest`; read on the page in a browser
- "After 18 of 20 charts the verdict is **Keep the current model**: 7 harmful misses by the candidate alone, 1 by the current model alone." | tests/test_api.py:24 | by hand: 7 or more of 8 falls on one side 9 times in 256, 3.5%, under 5%; `pytest`; the step pressed in a browser
- "The word "planned" is in all 7 of its misses." | tests/test_api.py:36 | `pytest`
- "The nursing question moves to the candidate after 11 of 22 charts." | tests/test_api.py:32 | `pytest`, the guided path; the step pressed in a browser
- "The therapy question stays, because 600 charts are too few to clear it." | tests/test_review.py:50 | `pytest`; the page says 3,051 charts at the same rates
- "One question moves, another needs more reading, and the page warns that the limit was changed late." | tests/test_api.py:40 | `pytest`; the step pressed in a browser
- "The reader does not see which model gave which answer until the verdict is fixed." | src/swapdesk/review.py:42 | `pytest`, test_no_text_tells_which_model_said_what_before_the_verdict; The swap and Release note read in a browser after one answer. The limit: the answers of both models are in the data the page holds
- "Reading stops when each way the unread charts could turn out gives the same verdict." | src/swapdesk/engine.py:86 | `pytest`, test_reading_stops_when_the_unread_charts_cannot_change_the_verdict
- "Code drops a quote that is not in the note word for word." | src/swapdesk/marks.py:94 | `pytest`; a stand-in model that sent one real and one made-up sentence: only the real one was marked
- "Without a model, a fixed word list marks the note, and the page says so." | src/swapdesk/marks.py:71 | `pytest`; the container with no address and with a dead address, read in a browser
- "**Privacy:** the server keeps no copy of the notes." | src/swapdesk/main.py:47 | read: no handler writes to a file or a global
