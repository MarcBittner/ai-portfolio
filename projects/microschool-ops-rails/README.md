# microschool-ops-rails

A microschool has a handful of staff and every one of them touches enrollment, attendance and family billing. This is a Ruby on Rails 8 service for that day-to-day work, built with Hotwire (Turbo and Stimulus), PostgreSQL and Redis-backed background jobs. A director reviews each application against the school's rules, teachers take attendance on one screen, and families are billed from a ledger that cannot charge or credit twice.

**Live:** https://microschool-ops-rails.demo.tanglement.ai (the school, families and children are fictional).

## Try it (about three minutes)

1. **Enrollment review** opens on four applications. Each shows the rules it triggers (R1 to R4).
2. Open **Priya Raman** and press *Approve*. It is refused because two flags are open, and the refusal is written to the audit trail.
3. Try to waive **R1** on **Maya Okafor**: a full cohort cannot be waived, only waitlisted. Open **Theo Lindqvist**: his age is outside the band, so a director can waive it, but the button stays disabled until the written reason is long enough (a Stimulus controller).
4. Open **Jonah Weiss**, who has no flags, and approve him. The cohort's seat count changes.
5. **Attendance**: mark a student present, late or absent. The mark updates in place (Turbo Stream) and a Sidekiq job drafts the family's weekly note. The note appears on the page when the job finishes, pushed through Redis by Turbo Streams.
6. **Family billing**: run the monthly invoices, then run them again. The second run creates nothing. Post a payment, then press the button again with the same key: it is recognised as a replay and credited once.
7. **Audit trail** shows every step, chained by SHA-256, with a live integrity check.

## Why it is built this way

- **Code decides, people sign off.** Flags come from plain Ruby checks that answer the same way every time. A director decides what a flag means for a family; nothing is approved while a flag is open.
- **Some rules are not negotiable.** A full cohort can be waitlisted, never waved through. Records must be on file before sign-off.
- **Money is idempotent.** Every charge and payment carries a unique key, so a retried job or a double-clicked button cannot double-bill.
- **Slow work leaves the request.** Invoice runs and note drafting go through ActiveJob on Sidekiq and Redis, and results come back to the open page over Turbo Streams.
- **An optional model writes the note, the numbers are checked.** If a gateway is configured, a model rewrites the weekly note in warmer words; any answer that contains a number not in the attendance facts is dropped for the plain template.
- **Native-ready.** The layout drops its navigation inside a Turbo Native web view, and `/configurations/ios_v1` serves a Hotwire Native path configuration. No native app shell is built here.

## Technical details

Ruby 3.3, Rails 8.1 (Propshaft, importmap, turbo-rails, stimulus-rails), PostgreSQL 17 (jsonb waivers, unique indexes, advisory lock for the audit chain, row locks on approval), Redis 7 (Sidekiq 7 queue and the Action Cable adapter), Puma. In the demo container Postgres and Redis run beside the app; set `DATABASE_URL` and `REDIS_URL` to use external ones.

| Path | What it does |
|---|---|
| `app/services/policy.rb` | The four rules and the checks |
| `app/models/enrollment.rb` | Decisions, sign-off gate, locks, audit |
| `app/models/ledger_entry.rb` | Idempotent charges and payments |
| `app/models/audit_event.rb` | Hash-chained audit log |
| `app/jobs/` | Monthly invoice job, weekly attendance note job |
| `app/views/` | Turbo Frames and Streams pages |
| `app/javascript/controllers/` | Stimulus controller for the waiver reason |

```bash
cd projects/microschool-ops-rails
bundle install
export DATABASE_URL=postgres://postgres:postgres@localhost:5432/microschool_test
RAILS_ENV=test bin/rails db:create db:schema:load test
# development: bin/rails db:setup && bin/rails server, plus `bundle exec sidekiq` with a local Redis
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable model wording for the weekly note.
