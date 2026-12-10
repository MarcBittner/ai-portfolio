# jobsite-offline-sync-desk

Construction crews edit tasks on plan sheets in places with no signal. When they reconnect, the cloud has to merge everyone's work without losing an edit, applying it twice, or breaking the older app still installed on someone's phone. This is a small Ruby on Rails service that does exactly that, with a page that walks through it.

Live: https://jobsite-offline-sync-desk.demo.tanglement.ai

The jobsite, people and tasks are synthetic.

## What to try (about three minutes)

1. **Go offline and edit.** A foreman's tablet and an electrician's phone lose signal and keep saving changes. The office marks one of the same tasks blocked.
2. **Foreman tablet reconnects.** Its edits apply, and one merges with the office change because they touched different fields. The reply is lost, the tablet resends, and nothing is applied twice.
3. **Old phone reconnects.** It still uses version 1 of the API. It says a task is done that the office says is blocked, so the status is held for a person instead of being overwritten.
4. **Explain from the change log.** Answers the support ticket "did the app lose my update?" with references to the exact changes.
5. **Check an API change.** See which proposed changes would break phones already in the field.
6. **Catch up after 10,000 changes.** One device syncs them in pages, with timings and the database query plan.

## Why it is built this way

- **Merge by field, not by record.** Two people editing different things about one task should both win. A person is asked only when they changed the same field.
- **Every edit has an id.** Bad connections mean resends. A unique index on the id makes the second copy a no-op.
- **Version 1 is a promise.** Old apps get the old response shape, including a status they understand, and cannot blank fields they have never heard of.
- **Code decides, the model only words it.** The cause of a held edit comes from the change log. A language model may phrase the answer; if it cites a change that does not exist, or leaves out the held one, the page shows the rule-written answer and says why.

## Run it

```
docker build -t jobsite-offline-sync-desk .
docker run -p 8080:8080 jobsite-offline-sync-desk
```

Tests and the labelled cases: `bundle install && RAILS_ENV=test bundle exec rails test && RAILS_ENV=test bundle exec rails db:schema:load eval`.

## Technical details

- Ruby 3.3, Rails 8.1, SQLite through Active Record, Puma. One container, non-root, read-only filesystem apart from `/tmp`; health at `GET /health`. State resets on restart.
- `app/services/merge.rb` is the three-way merge as a pure function. `sync.rb` is the push and cursor pull, `wire.rb` the per-version shapes, `contract.rb` the compatibility check.
- JSON API: `GET /api/v1/sync?cursor=0`, `GET /api/v2/sync?cursor=0&limit=500`, `POST /api/v1/ops` and `/api/v2/ops` with `{"op_id","task_id","base_seq","fields":{}}`.
- Sync order is a monotonic sequence number with an index, so catching up reads only what changed. The sequence is assigned inside a SQLite write transaction; on a database with concurrent writers it would need a database sequence and a safe low-water mark for readers.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it is busy, step 4 uses the rule-written answer.
