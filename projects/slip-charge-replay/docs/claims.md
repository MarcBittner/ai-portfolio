# Claims

- "Code decides the verdict, the model only words a note." | app/services/replay.rb:24 | local run of the five changes; the note call does not write the run
- "A note is screened for new numbers." | app/services/review_note.rb:37 | bin/rails test (987654 is refused); second readers found "28.10" and "28,5" accepted
- "A plain unknown number, such as 987654, brings back a fixed template." | app/services/review_note.rb:37 | bin/rails test
- "Plain approvals are filtered on a blocked run." | app/services/review_note.rb:39 | bin/rails test ("Looks good to me." refused); second reader tried spacing variants, which pass
- "The API refuses to ship a blocked run." | app/controllers/desk_controller.rb:24 | POST /api/runs/1/ship on a local run: 409
- "The past ledger is the specification." | test/replay_test.rb:9 | bin/rails test; db/seeds and app/services/season.rb read
- "It reads Blocked, with 285 bookings under **Changed outside it**, and **Ship it** is greyed out." | app/services/replay.rb:18 | live address and local run: 285
- "Press **Treat European prices as VAT included**, then **Replay last season**. It is blocked again, because the code also reached the Canadian marina." | app/money/changes/euro_vat_included.rb:6 | local run: blocked, outside region Nova Scotia only

## Not run

- The Docker image was not built.

## Pictures

Pending.

## Unsure

Nothing.
