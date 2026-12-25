# README claims

- "Readiness is worked out from the records each time." | src/closeout/rules.py:11 | pressed the fixes on the live demo and watched the status change; test_each_sample_problem_is_found passed
- "While a project is open, its status comes from the list of open items, so there is no "ready" box to tick." | src/closeout/rules.py:57 | read status(); no request sets a status
- "The server refuses an early release or close." | src/closeout/app.py:97 | posted release and close for blocked P-24107 to the local app: both 409
- "A model's action text is taken from the call notes." | src/closeout/notes.py:43 | ran extract with a reply that invented a quote (test) and one that quoted a fragment
- "The limit: a fragment can drop a "not", a blank quote can pass, and the model alone says whether the action holds the invoice." | src/closeout/notes.py:47 | note "no need to retest the relay" gave the action "retest the relay", holding the invoice
- "The chase note is built by code." | src/closeout/rules.py:70 | pressed Draft chase note on the live P-24121: the four open items, grouped under M. Haddad
- "Some broken replies, such as an empty list of choices, are not caught and the request fails." | src/closeout/notes.py:30 | stubbed the reply {"choices":[]}: extract raised IndexError
- "the API takes a note of 10 to 1500 characters." | src/closeout/app.py:29 | read Note limits, the [:8] slices and MAX_ACTIONS
- "One call adds up to 8 actions, and a project holds up to 30." | src/closeout/app.py:134 | read the [:8] slices and MAX_ACTIONS
- "nine sample projects, with dates counted back from the day of the last start or reset." | src/closeout/data.py:30 | counted the rows in sample(); the tiles showed 2, 5, 1 and 1

## Not run

- `cd projects/closeout-readiness-desk` was not typed as such; the other commands were run in that folder, with port 8011 instead of 8000.
- A model reply on a local copy: no gateway is set here. The live demo answered with a small model.

## Pictures

Pending. Not taken in this batch.

## Unsure

Nothing.
