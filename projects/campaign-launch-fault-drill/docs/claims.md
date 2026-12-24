# Claims and what was run

- "The launch can break in 11 ways, and 4 of them need only one fault." | tests/test_api.py:21 | pytest for the 11; the four were worked out by hand from the file and read on the page
- "The first path shows a worker that restarts and asks the model again: Budget works with 1,500 points, Offers with 1,750." | tests/test_api.py:23 | pytest, and the page in a browser
- "One change is enough: save the model's answer." | tests/test_fix.py:42 | pytest
- "Nine more changes come up, with the team that has to make each one and what breaks without it." | tests/test_fix.py:33 | pytest counts ten from the start; the nine after the first were counted on the page
- "It still holds." | tests/test_fix.py:26 | pytest with up to four faults, and the page with up to three
- "After a lost reply the worker cannot know what happened." | src/drill/play.py:155 | reading: a lost call, a lost reply and a slow call leave the worker with the same knowledge
- "The app plays both cases, and the case where the call arrives after its own cancel." | tests/test_play.py:43 | pytest
- "The app tries to drop each service change before each change in the worker." | src/drill/fix.py:103 | pytest, and reading the order of the loop
- "No change in the result can be left out, but another set of the same size may exist." | tests/test_fix.py:123 | pytest on a workflow where one round of dropping was not enough, and 600 random workflows in a script that is not in the repository
- "On both samples and on half-changed contracts it must break in exactly the ways the search lists." | tests/test_play.py:85 | pytest, and 150 random workflows of up to five steps with no difference
- "Equal situations are joined, so the sample needs 561 of them for two faults." | tests/test_api.py:21 | pytest
- "A search stops after 6 processor seconds." | tests/test_api.py:70 | pytest with shorter limits
- "The search for changes, with all its searches, stops after 15." | tests/test_api.py:70 | pytest with shorter limits; eight steps with three faults took about 2 s in the container
- "The browser stores the text and unchecked edits and sends the text with each request, so visitors share nothing." | src/drill/main.py:1 | typed an edit, changed the sample and reloaded in a browser; the server has no store
