# therapy-match-booking

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://therapy-match-booking-demo.tanglement.dev

![booking screen with coverage verified and therapists to choose from](docs/screenshot.png)

Someone looking for online therapy wants to know what it will cost and who can see them. This app checks their insurance, shows only therapists licensed in their state, and books the first session, even when the insurer's system is down. All people, plans and therapists are invented.

## Try it

1. Press **Maya, New York**, tick **Simulate insurer outage**, then press **Check coverage**. After three attempts it shows **Coverage pending**.
2. Leave **Anxiety** selected and press **Find therapists**. You see therapists licensed in New York, why each one matches, and how many are hidden.
3. Press any time. **Session booked** appears.
4. Press **Send the same request again**. The server returns the same booking and creates no second session.
5. Press **Care team view**. You see the three failed insurer calls. Press **Re-check coverage** and the booking turns to **Verified** with a $25 copay.

## Why it is built this way

- State licensing is a filter, not a ranking weight, and the server checks it again when booking.
- The insurer's field names stay in one adapter. The rest of the app sees only verified, not covered or pending.
- An insurer outage does not block booking, because losing the person is worse than confirming the cost later.
- Booking needs an `Idempotency-Key`, so a double click cannot create two sessions.

The full record, with the cost of each choice, is in [docs/design.md](docs/design.md).

## Technical details

- React 18 front end built with Vite. Node 20 API on Express 4. In-memory store.
- `server/eligibility.js` calls the insurer over HTTP with a one second timeout and three attempts. The insurer is a stand-in in `server/insurer.js`, served by the same app.
- `server/matching.js` ranks by shared topics and preferred time. No language model.
- API described at `/api/openapi.json`. Errors name the field; a taken time is a 409.
- `npm test` covers licensing, ranking, field translation, retries and timeouts, idempotent booking, taken times and input errors.
- Not included: a database (a restart empties it, and visitors share the data), sign-in, payment, a real insurer connection.

```sh
npm install && npm run build && npm start   # http://localhost:8080
```
