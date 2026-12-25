# Claims

- "The route is data." | src/flows.js:14 | added a "leave" flow to flows.js in a copy: it started and waited for its approver
- "Calls go over HTTP with a scoped token." | src/server.js:23 | live run showed HTTP 201 on Teams and SharePoint steps; asking the token endpoint for Mail.Send gave 400
- "Time is a clock the app moves." | src/engine.js:92 | live +24 h produced the reminder; the clock is one value in the engine
- "The step decides who may approve." | src/engine.js:82 | live: finance approver refused with 403; "by" is taken from the request body
- "a new path is mostly a new entry" | src/flows.js:14 | same run as the first line
- "Use Node.js 22." | Dockerfile:7 | Node 20 is the image used; tests and server run here on Node 22.24

## Not run

- Docker image not built.
- All Try it steps were run on the live address with Chromium. The build and tests were run in a copy; `npm start` there was `node src/server.js`.
- `npm test` fails on Node 22 (`node --test tests/`), so the README gives the test file by name.

## Pictures

pending

## Unsure

