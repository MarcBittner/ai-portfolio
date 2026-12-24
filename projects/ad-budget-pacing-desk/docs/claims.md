# Claims in the README of ad-budget-pacing-desk

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

- 01 | app/views/desk/show.html.erb, hours are printed as two digits from 0 to 23
- 14:00 | desk_controller.rb, DEFAULT_HOUR is 14

## Sentences

- "for the rollup button, open a second terminal here, repeat the export line, then: bundle exec sidekiq -q default" | config/database.yml:4 | ran the worker both ways: without the exports 1 view stayed waiting, with them 0

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with Ruby 3.3, Rails 8.1, PostgreSQL 15 and Redis, on a fresh database and on other ports than the defaults. The Sidekiq worker in the comment was run too, with the export line repeated.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows the campaigns after the ad requests of step 3. `after.webp` shows step 4 and the rollup. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
