# Claims checked for the README

- "Each decision carries its reason." | src/autofill/matcher.py:28 | Read all four forms in the local app: each row had a reason
- "Some fields are skipped on purpose." | src/autofill/matcher.py:7 | "Company name", "Referrer name" and "Pronouns" were skipped
- "In a trial, "Emergency contact phone" was filled with the applicant's own number." | src/autofill/matcher.py:44 | Called match_v2 with that label: status filled, key phone
- "A missed field and a wrong fill are counted apart." | src/autofill/api.py:82 | Read the regression table: columns correct and wrong
- "A new rule takes effect at once." | src/autofill/api.py:63 | Pressed Add rule: the fill rate went from 83% to 100% and the regression passed
- "The fill rate goes to 83%, and each row gives its reason." | src/autofill/api.py:44 | Read in the local app
- "1200 sample job listings come out as 4 unique ones, with the time of each stage." | src/autofill/pipeline.py:18 | Pressed Run pipeline: "1200 listings in, 4 unique out"
- "In a test browser its request was blocked, because the server sends no cross-origin permission." | extension/content.js:10 | Loaded a copy of the extension, pointed at the local server, in Chromium: "blocked by CORS policy: No 'Access-Control-Allow-Origin' header"

## Not run

- The live address: blocked by the network here. Steps 1 to 5 were done on the app running locally. The old README gave no address; it is taken from `catalog.json` at the top of the repository.
- The extension against the live address: only against the local server.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
