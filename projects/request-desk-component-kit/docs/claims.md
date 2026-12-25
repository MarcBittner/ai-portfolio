# Claims

- "The server checks the moves." | src/store.js:56 | local copy: PATCH by requester 403, by engineer to approved 403
- "A requester cannot change a status." | src/store.js:56 | npm test 11/11
- "A flagged request can be approved only by the security reviewer." | src/store.js:57 | local walk: Raj refused, Mei approved
- "Statuses move one way." | src/store.js:4 | read TRANSITIONS; test "illegal transition is a 409"
- "A retry does not create a second request." | src/store.js:44 | local walk: retry answered 200, nothing new
- "The parts are web components." | public/kit/kit.js:1 | read
- "Tokens stand in for sign-in." | src/auth.js:3 | read
- "Anyone can ask for any sample user's token, so this shows role checks and not identity." | src/auth.js:14 | POST /api/token takes only a user id
- "The form says the title needs 5 characters." | src/store.js:75 | local walk
- "Size limits: request bodies up to 16384 bytes and list pages up to 50 rows." | src/server.js:30 | read

## Not run
- Try it on the live address: on 24 December it redirected to the source code on GitHub. Walked on a local copy.
- `npm start` as printed: the server was started with `node src/server.js` on another port.

## Pictures
pending

## Unsure
- none
