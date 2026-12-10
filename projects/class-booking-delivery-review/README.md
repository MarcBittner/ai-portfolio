# Class booking backend and delivery review

![The booking scenarios and the team delivery review](docs/screenshot.png)

Two jobs of a backend engineering leader at a class-booking platform, on one page: members must never be double-booked, and every team needs a few delivery measures everyone trusts.

**Live demo:** https://class-booking-delivery-review.demo.tanglement.ai (all data is made up)

## Try it (about 3 minutes)

1. **Retry without protection.** A phone loses signal and the app retries. One member ends up holding four spots.
2. **Retry with an idempotency key.** The same four requests hold one spot.
3. **40 people rush 12 spots.** Twelve are confirmed, 28 join the waitlist.
4. **Cancel in a full class.** The first person waiting moves up.
5. Pick a team. The page names what to fix first and why.
6. **Draft the 1:1.** A model drafts the conversation with that team's manager.
7. **Try a draft with an invented number.** It is rejected.

## Why it is built this way

- The database decides who gets the last spot, so two requests cannot both see it as free.
- A retried request returns the first answer instead of booking again.
- Code ranks the problems. The model only writes the conversation, and its draft is dropped if it picks a different problem or states a number the data does not have. The page says who wrote what you are reading.
- Measures are about teams and their systems, and the draft is a set of questions, not a score for a person.

## Technical details

- ASP.NET Core 8 minimal API, plain HTML front end.
- SQLite for the demo, so each scenario runs against its own throwaway database. A unique index on the idempotency key and an up-front write lock give the two guarantees.
- The model is a small shared free one; when it is busy the page uses a template and says so.

| Route | Does |
|---|---|
| `POST /api/scenarios/{name}` | `retry-unprotected`, `retry-protected`, `rush`, `cancel` |
| `GET /api/teams` | Each team with its misses, worst first |
| `POST /api/teams/{id}/coach` | Drafts the 1:1 and checks it |
| `GET /health` | Health check |

```bash
LLM_GATEWAY_URL=http://localhost:8080 dotnet run --project src/ClassBooking.Api   # the variable is optional
dotnet test tests/ClassBooking.Tests
docker build -t class-booking . && docker run -p 8080:8080 class-booking
```
