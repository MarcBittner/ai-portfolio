# What backs the README

Each line: the sentence, where the code is, what was run.

- "A fix is run before it is called checked." | src/apidesk/diagnose.py:141 | pytest (24 passed); browser walk of the six tickets; skip=900 reads as not solved
- "The causes come from fixed rules, not a language model." | src/apidesk/diagnose.py:47 | read the code: no model call; sent the same request twice
- "The developer says what they want." | src/apidesk/app.py:17 | browser walk with each of the three choices
- "The code examples are run in the tests." | tests/test_desk.py:70 | pytest ran 12 examples, six tickets in two languages
- "The check below it reads "HTTP 200, 60 of 60 matching rows received", and examples in Python and JavaScript follow." | src/apidesk/diagnose.py:162 | browser walk
- "It lists five findings and one corrected request." | src/apidesk/diagnose.py:53 | browser walk with the filled-in request: five findings

## Not run

- The live address: the network of the machine that wrote this refuses it. The steps were walked on a local server.

## Pictures

- docs/main.webp and docs/after.webp are pending. They come from a script later.

## Unsure

- Nothing open.
- "The answers you published, with one how-to page in Markdown that holds them all" | src/apidesk/static/app.js:87 | a second reader published two answers: the screen showed a single "How-to page in Markdown" block
