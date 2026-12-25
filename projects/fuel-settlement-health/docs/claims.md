# Claims

- "The plan is measured, not written down." | lib/query_plan.rb:12 | walked: plan changed after the index
- "The index is built with `CONCURRENTLY`." | lib/query_plan.rb:4 | read; PostgreSQL behaviour, not run with a writer
- "The fixed job charges a retried purchase once." | app/jobs/settle_idempotent_job.rb:13 | walked: 0 charged twice; rake test
- "Repeating failures share a line." | app/models/job_failure.rb:9 | walked table on live
- "The stand-in loses the reply for every fourth purchase on its first try, so 20 purchases give 5 retries." | app/jobs/card_network.rb:6 | walked

## Not run
- The five README commands were run in ruby, postgres and redis containers, not on a local Ruby.

## Pictures
pending

## Unsure
