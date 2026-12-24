# Claims in the README and what was run

The live address was out of reach of the network used here, so "local" means the app built from this folder and driven in Chromium. The model was a stand-in server that returned replies chosen to pass or to break the checks.

- "The fault is reproduced, not described. The page calls the API with the developer's settings and draws what comes back. The limit: the API is a small imitation inside this app, not a real content system." | lib/view.ts:30 | local: the 404 and 401 on the page are the API status codes, and the requests are listed under the page
- "Fixed means that the page shows it. Each question has a test on the drawn page, such as the author names being there. The limit: it is one test per question. The question about old content also asks for the latest cache version. The German page counts as fixed once its headline is in German." | lib/tickets.ts:12 | npm test: each of the six starts broken and passes after its fix. Read: the language test compares only the hero headline
- "An AI reply must name the fix. A reply without the right setting is replaced by the template. The limit: the check looks for a word. A reply that advised against `draft` passed it." | lib/reply.ts:44 | stand-in reply without the fix: template used. Broken on purpose: Never use draft passed, the stated limit
- "Replies with web links or code blocks are dropped. This stops made-up addresses that start with http. The limit: an address written without http got through." | lib/reply.ts:45 | stand-in reply with https: The draft made up a link, template used. Broken on purpose: www.madeup.example/docs passed, the stated limit
- "The code sample does not come from the model. Code builds it from the settings you chose. The limit: it is a starting point, and the app does not run it." | lib/reply.ts:4 | read: sample() builds the text from the ticket and the settings, and the reply route does not return code
- "Now it is a 401, because a public token cannot read drafts." | lib/view.ts:34 | local: 401, This token cannot read drafts. npm test: refuses drafts on a public token
- "Tokens: the two access tokens are demo values in the code. They open nothing outside this app." | lib/content.ts:13 | read: demo-public-token and demo-preview-token, compared only in lib/content.ts
- "Tests: each question starts broken and passes after its fix." | tests/desk.test.ts:24 | npm test: two tests for each of six questions
- "Model call: it sends no key and stops after 30 seconds." | app/api/reply/route.ts:16 | read: AbortSignal.timeout(30000) and no authorization header
- "Vitest, 15 tests" | tests/desk.test.ts:24 | npm test: 15 passed

## Not run

- The live address, and so a real model. The steps were walked locally with a stand-in model and once with none.
- The Dockerfile: no Docker daemon here.
- The code samples as code. They were read, not run.

## Pictures

- `docs/main.webp`: taken from the live page on 2026-12-24.

## Unsure

- No sentence is left open.
