# kaipod-learning-demo

A back office for a microschool founder, built the way the job description describes the work: from a customer's feedback line to a shipped feature. The school (Harbor Light), its families and its children are synthetic. It is a Ruby on Rails 8 app with Hotwire, PostgreSQL and Redis: a director reviews each application against the school's rules, a full class gets a waitlist that promotes the next family when a seat opens, and every move lands in a hash-chained audit log.

Independent portfolio demo built for KaiPod Learning; not affiliated with KaiPod Learning and not their product.

## Why this fits KaiPod Learning

KaiPod Learning's software is for microschool founders who launch and run schools. This demo is the operating loop of one such founder, in the stack the role names (Rails, Hotwire, Hotwire Native, Postgres, Redis):

- **Idea to deployment, from a customer line.** The home page opens with a fictional director's quote ("When a seat opens I call the next family myself, and then I forget who I already called") and links to the changelog entry that shipped the waitlist. The feature is real: a `WaitlistEntry` model, a promotion service, a Turbo Stream broadcast and tests.
- **LLMs used with judgment.** Code decides who is promoted: the first waitlisted family with no open rule, inside a row lock, exactly once. A model, when a gateway is configured, only writes the words of the family notice; the director edits the notice and marks it sent, and nothing leaves the app. Any model text with a wrong name or an invented number is dropped for the template. The page says this where it happens.
- **Full stack on an existing component set.** Server-rendered pages, Turbo Frames and Streams, one small Stimulus controller, no custom front-end build.
- **Native-ready.** `/configurations/ios_v1` serves a Hotwire Native path configuration as JSON to a native client and as a readable page to a browser: which routes are web views, which are native screens, which bridge components are planned. No iOS or Android app is built here, and neither are the bridge controllers.

## Try it (about three minutes)

1. **Enrollment gate** opens on Maya Okafor, the first flagged application. Rules R1 (class full) and R3 (records missing) are open and Approve is disabled. The server also refuses a forged approve request and writes the refusal to the audit trail.
2. **Classes and waitlist**, then Explorers (6 of 6 seats). Press *Enroll* to add a seventh student: the new family is waitlisted at position 1.
3. Press *Withdraw* on any student. The next eligible family is promoted live over a Turbo Stream, a notice draft appears, and an audit row is appended. Edit the notice and press *Mark as sent*.
4. **Hotwire Native screens** (`/configurations/ios_v1`), best at phone width.
5. **Audit trail** shows each row's first 8 hash characters and a live chain check. **Reset demo data** in the footer restores the seed; the data also resets on container start and after 30 idle minutes.

## Where AI is used and where tested code decides

| Step | Who decides |
|---|---|
| Rule flags, approval gate, waitlist order, promotion, seat counts, audit chain, billing | Plain Ruby, tested, no model |
| Family notice wording | Template ("Template draft (no model)"); with `LLM_GATEWAY_URL` set, a model rewords it and code checks names and digits |
| Attendance note wording | Same pattern |

The guided path needs no model call.

## Technical details

Ruby 3.3, Rails 8.1 (Propshaft, importmap, turbo-rails, stimulus-rails), PostgreSQL 17 (jsonb waivers, unique indexes, advisory locks, row locks), Redis 7 (Sidekiq 7 queue and the Action Cable adapter), Puma. In the demo container Postgres and Redis run beside the app and the data is rebuilt on start; set `DATABASE_URL` and `REDIS_URL` for external ones. The demo state is shared by all visitors; *Reset demo data* restores it.

| Path | What it does |
|---|---|
| `app/services/policy.rb` | The four enrollment rules |
| `app/services/waitlist.rb` | Enroll, withdraw and promote under a class row lock; Turbo Stream broadcast |
| `app/models/waitlist_entry.rb` | Waitlist position and eligibility |
| `app/services/promotion_notice.rb`, `app/jobs/promotion_notice_job.rb` | Notice template and the checked model rewording |
| `app/services/hotwire_native/path_config.rb` | The path configuration and the screens page |
| `app/models/audit_event.rb` | SHA-256 hash-chained audit log |
| `app/services/demo.rb` | Seed reset |

```bash
cd projects/kaipod-learning-demo
bundle install
export DATABASE_URL=postgres://postgres:postgres@localhost:5432/kaipod_test
RAILS_ENV=test bin/rails db:create db:schema:load test
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable model wording. Originally derived from `projects/microschool-ops-rails`, which is unchanged.
