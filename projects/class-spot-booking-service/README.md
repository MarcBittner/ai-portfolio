# class-spot-booking-service

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://class-spot-booking-demo.tanglement.dev

![classes, waitlists and service health](docs/screenshot.png)

A service that sells spots in fitness classes has to get small things right at busy moments: two people want the last spot, a phone retries a request, a class is cancelled late, or the studio's own system stops answering. This demo is a booking backend that handles each of these, on one page you can try. All members, studios and classes are invented.

## Try it

The first load after a quiet period can take a minute.

1. Press **Reset sample data**. Reformer Pilates is full and Cho is waiting.
2. Press **Cancel** next to Ava. Ava gets 8 credits back and Cho is booked from the waitlist.
3. Press **Retry a booking 3 times**. Three identical requests make one booking and one charge.
4. Press **Rush for the last spot**. Seven members ask for one yoga spot at once: one is booked and six wait.
5. Press **Take studio system down**, then **Cancel** next to Dev on Spin 45. It is a late cancel, so no credits come back. After a few seconds a red warning says the studio sync is behind. Press **Bring studio system back**: the warning clears and the studio receives the update.

## Why it is built this way

- Every change to a class first locks that class row, so capacity, the waitlist and credits are decided one request at a time. A database constraint also refuses to oversell.
- A booking request may carry an `Idempotency-Key`. The key is saved in the same transaction as the booking, so a retry returns the first answer instead of charging again.
- The update for the studio is written to an outbox table in the same transaction and sent afterwards with retries. A studio outage delays updates but never blocks or loses a booking.
- A studio update can arrive twice if the service stops between sending and recording it, so a real receiver should ignore repeats.

## Technical details

- Kotlin 1.9, Java 21, Spring Boot 3.3. Hand-written SQL through JdbcTemplate on an H2 database in PostgreSQL mode, held in memory.
- API: `GET /api/state`, `POST /api/bookings` (201 new, 200 replay, errors carry a `code`), `DELETE /api/bookings/{id}`, `GET /health`. Each booking write gets an `X-Request-Id`, a log line and a place in the health numbers.
- Tests run in CI through the real service: a rush on one spot, the same key sent in parallel, refunds, waitlist promotion, late cancel, error codes and studio outage recovery.
- Not included: sign-in, payments, a real studio system (it is simulated inside the same process) and durable storage. Data resets on restart, and visitors share it.

Run it:

```sh
docker build -t class-spot . && docker run --rm -p 8080:8080 class-spot
```
