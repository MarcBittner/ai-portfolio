# Claims

- "Its rewrites can change the order of kept pages." | src/noisecut/engine.py:161 | read search(): found and drops use the question's words, ranking uses planned queries
- "The sentence shown to you is the model's own and is not checked against the quote." | src/noisecut/answer.py:73 | read answer(): c['text'] is the model's answer field
- "Pages that share too few words with the question, counting built-in synonyms, are never considered and are not listed." | src/noisecut/engine.py:165 | read the found filter
- "A list-style title alone does not remove a page." | src/noisecut/engine.py:80 | read spam_score(): title adds 0.3, threshold 0.6
- "Asking how to restart a router after a power outage returns heat pump pages." | src/noisecut/engine.py:165 | ran search(): kept 3 heat pump pages
- "It finds 12 pages that look relevant and keeps 4." | src/noisecut/engine.py:165 | local page
- "Quoted sentences from the pages, or the model's sentences when it is chosen and usable" | src/noisecut/answer.py:64 | read answer(): falls back to quotes
- "The 42 invented pages, to read in full" | src/noisecut/corpus.py:1 | grep counted 42 pages
- "All pages" | src/noisecut/static/index.html:39 | tab name on the local page
- "among the pages considered for a question, those whose three-word runs overlap by half or more count as copies, and the later ones are dropped." | src/noisecut/engine.py:17 | read the duplicate loop

## Not run

No live address answers. The five Try it steps were run on a local copy with Chromium and rules only; tests (17 passed) and the eval gate ran here. The model path was not run.

## Pictures

Pending.

## Unsure

Nothing.
