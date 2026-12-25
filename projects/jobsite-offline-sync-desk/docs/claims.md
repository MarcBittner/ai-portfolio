# Claims

Run on a copy of the folder in a scratch directory: `bin/rails server -p 8800` with no model, and `-p 8801` with `LLM_GATEWAY_URL` set to a small stand-in endpoint on 8802. Page steps in Chromium, API probes with curl.

- "A resent edit is not applied twice." | app/services/sync.rb:14 | pushed op_id "a" twice, the second time for another task: "duplicate", nothing applied; page resends in steps 2 and 3 came back as duplicates
- "The old app cannot write priority or note." | app/services/wire.rb:16 | v1 push with note "" and priority "": both unchanged; a v1 push of status open unblocked a blocked task, stated as the limit
- "A model may word the answer, and its citations are checked." | app/services/explain.rb:26 | stand-in cited a change not in the log, or none: rule-written answer; stand-in said the app deleted the update and cited the held edit: shown as the model's answer
- "Runs hand-labelled merge and API cases when the page loads" | app/controllers/desk_controller.rb:7 | loaded the page: the table listed five classes, all passed
- "Then press 6 · Run it to sync 10,000 new tasks in pages." | app/services/load_run.rb:3 | pressed it: "10000 of 10000 changes synced in 20 pages"
- "A pull returns at most 500 tasks." | app/services/sync.rb:2 | read the clamp in Sync.pull; the catch-up run took 20 pages for 10000 rows
- "a very long reply that passes the citation check makes the page return an error." | app/controllers/desk_controller.rb:25 | stand-in replied with the held citation plus 8000 characters: CookieOverflow

## Run

- On the copy: `bundle install`, `bundle exec rails test` (11 runs, 0 failures), `bin/rails db:schema:load db:seed`, `bin/rails server` with a port set. Also `RAILS_ENV=test bundle exec rails db:schema:load eval`: all cases passed.
- Try it steps 1 to 5: driven in Chromium.

## Not run

- The live address: this session's network refuses the host.
- Port 3000 itself: ports 8800 and 8801 were used.
- `docker build`: not run; the README does not print it.
- A real model: only a stand-in endpoint was used.

## Pictures

- pending: docs/main.webp and docs/after.webp

## Unsure

- None.
