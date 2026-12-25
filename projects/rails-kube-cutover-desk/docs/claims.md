# Claims checked

- "The model advises and rules decide." | app/services/review.rb:16 | live: model proposed Deployment, rules required CronJob
- "A wrong kind from the model is flagged." | app/services/review.rb:24 | bin/rails test: 10 runs, 0 failures; live kind rejected
- "A note's digits are looked up in the data." | app/services/rollback_judge.rb:44 | read the code; live note passed with a wrong meaning, stated as the limit
- "A blocked release needs a written reason." | app/controllers/release_controller.rb:6 | read the code; test/integration/flow_test.rb
- "A minute breaches when the canary error rate is above twice the baseline, at least 1%. Three in a row roll back. A minute under 200 requests is not judged." | app/services/rollback_judge.rb:16 | live: three scenarios gave rollback, promote, hold
- "200 invented payments, stopped after 120 and rerun, written to a real table." | app/services/ledger_drill.rb:1 | live drill: 320 bank calls, 200 posted with a key

## Not run

The Try it steps were run on the live address. bin/rails test and eval ran in a ruby:3.3 container (17 of 20 cases exact). No Docker image was built.

## Pictures

pending

## Unsure

none
