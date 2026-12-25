# Claims checked

- "Each partner's field names live in one short Ruby class." | app/services/connectors/base.rb:11 | read the three connectors; the page shows their source
- "Pushes and pulls end in one method that ignores old news." | app/services/ingest.rb:4 | live demo: repeats ignored, older version stale
- "Two buyers ordering at once cannot both get the last item." | app/services/place_order.rb:6 | bin/rails test (race_test.rb); pressed Two buyers, one bag live: one paid, one refused
- "A retried push sends the current figure." | app/jobs/publish_availability_job.rb:26 | marketplace down, recount, replay: dead letter list cleared and parity in step
- "Signed with HMAC-SHA256. A well-formed event with a wrong signature gets 401, and a unique inbox row per partner and event makes a repeat harmless." | app/services/inbox.rb:5 | POST with signature nope gave 401 on a local run
- "A cursor per feed moves after each event is handled, three events to a page." | app/jobs/pull_job.rb:4 | read the code

## Not run

Every Try it step was run on the live address and again on a local copy in production mode (ruby:3.3, postgres:17, redis:7 containers). bin/rails test: 10 runs, 0 failures. No Docker image was built.

## Pictures

pending

## Unsure

none
