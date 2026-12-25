# Claims

Run locally with Node 22 and a local Redis: `npm install`, `npm run typecheck`, `npm test` (10 pass), `npm run build`, start. Try it was run on the live address with a headless Chromium.

## Claims checked

- "A translation is refused if it is empty after trimming spaces, or longer, after trimming, than three times the source plus 20, counted in UTF-16 units." | src/phrases.ts:17 | npm test
- "It must keep the same groups of the digits 0 to 9, and the same `{name}` placeholders written with A to Z and underscores." | src/phrases.ts:9 | npm test; live page: cart line refused
- "A job gets three tries with growing waits." | src/queue.ts:51 | live page: failed after 3 tries
- "Then its cell shows the reason, and a typed edit goes through the same check." | src/server.ts:93 | live page: edit without {count} refused
- "The limit: there is no login, so anyone who opens the demo can edit." | src/server.ts:52 | read the routes; key is served to the page
- "phrase, job and fault requests refuse a body over 16,384 bytes." | src/server.ts:26 | read body()
- "Without a gateway, phrases outside the glossary fail." | src/mt.ts:30 | npm test: unknown phrase without a model errors

## Not run

- `docker build`: no Docker run here.
- A model gateway was not set locally; the model path was seen on the live address only.

## Pictures

Pending. A script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
