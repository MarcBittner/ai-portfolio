# Class booking backend and delivery review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://class-booking-delivery-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Someone who runs a class-booking service has two worries. A member on a bad connection
must not end up holding the same spot four times, and each engineering team needs a few
delivery measures that can be discussed calmly. This page shows both.

**Live demo: [class-booking-delivery-review.demo.tanglement.ai](https://class-booking-delivery-review.demo.tanglement.ai)**

All members, teams and figures are invented.

![The booking scenarios above the team delivery review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/class-booking-delivery-review/docs/main.webp)

## Try it

1. Press **Retry without protection**. A phone loses signal and the app retries, and Ana ends up holding 4 seats.
2. Press **Retry with an idempotency key**. The same four requests leave Ana holding one seat, and the log marks the repeats as replayed.
3. Press **40 people rush 12 spots**. The result reads "12 confirmed, 28 waitlisted". Then press **Cancel in a full class** to watch the first person waiting move up.
4. In the team table, pick **Studio scheduling**. The review says to fix direct reports per manager first, and lists the other misses under it.
5. Press **Draft the 1:1 with this team's manager**, then read who wrote it under the draft. Press **Try a draft with an invented number** and the page rejects the figure 63.

## What it does

| Part | What it does |
|---|---|
| Class booking | Runs the booking code on a fresh database for each button press |
| Delivery review | Compares four teams with seven standards and names what to fix first, if anything |
| Draft the 1:1 | Writes an opening and questions for a talk with the team's manager |
| Draft with an invented number | Shows the number check rejecting a prepared bad draft |

## How the AI is kept honest

The model only writes the 1:1 draft.

- **Code picks the problem to fix first.** Each measure is compared with a fixed limit, and the misses are sorted by how far past the limit they are, as a share of the limit. The limits are fixed in the source and cannot be changed on the page.
- **A draft must name the same first problem.** The model returns a focus field, and a draft whose field differs from the computed one is replaced with a template. This checks that field only. It does not read the sentences to see what they are about.
- **Digits in a model draft are compared with the team's data.** Each run of digits, with its decimal part, has to match as written one of this team's missed values or limits, or 1 or 2. It can miss numbers spelled as words, a listed number on the wrong measure, a minus sign or leading point, and a number split by a comma.
- **The page says who wrote the draft.** With no model address set, or when the call returns an HTTP error or times out, a template is shown with that reason. This covers those failures, not every malformed reply a model service could send.

![A draft with an invented number, rejected by the check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/class-booking-delivery-review/docs/after.webp)

The two booking guarantees are plain code. Each reservation takes SQLite's write lock before
it counts the taken seats, and the idempotency key column is unique. A key repeated for the same
member returns the stored reservation with its current status. These hold for one database file, which is
what the demo uses.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[ASP.NET Core minimal API]
  A --> S[Booking scenarios] --> D[(SQLite file, one per run)]
  A --> R[Delivery review in code]
  A --> C[Draft check]
  C -->|optional| M[Model service over HTTP]
```

## Stack

| Layer | Choice |
|---|---|
| API | C#, ASP.NET Core minimal API on .NET 8 |
| Page | One HTML file with an inline script |
| Data | SQLite through Microsoft.Data.Sqlite |
| AI | A chat completions service, if you set `LLM_GATEWAY_URL` |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. The last command prints the local address to open.

```bash
cd projects/class-booking-delivery-review
dotnet test tests/ClassBooking.Tests
dotnet run --project src/ClassBooking.Api
```

To get model drafts, set `LLM_GATEWAY_URL` to a service that answers
`/v1/chat/completions` without a key or a model name, since the app sends neither.

## Technical details

| Route | What it does |
|---|---|
| `POST /api/scenarios/{name}` | `retry-unprotected`, `retry-protected`, `rush`, `cancel` |
| `GET /api/teams` | Each team with its misses, worst first |
| `POST /api/teams/{id}/coach` | Returns a checked model draft or the template; some malformed model replies make it fail |
| `POST /api/teams/{id}/bad-draft` | Returns the prepared bad draft and why it fails |

- **Privacy:** when a model address is set, the service receives the team name, up to two of its worst misses and the first address in the `x-forwarded-for` header of your request.
- **Data:** the teams and standards are constants in the source. Each booking scenario uses a temporary database file, deleted after the run.
- **Tests:** they cover replayed keys, a key reused for another member, a 40 request rush repeated five times, waitlist promotion, the ranking and the draft checks.
- **Not included:** there is no sign-in, no booking screen for members and no real class schedule.
