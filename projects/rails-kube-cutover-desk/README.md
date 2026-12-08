# Cutover desk: moving a Rails payments monolith to Kubernetes

An old Rails application on a few servers is full of code that assumes there is one server: PID files, host crontabs, caches in process memory, batches that call a bank with nothing to stop a second send. This app finds those assumptions, proposes the Kubernetes shape for each workload, and answers the question that matters on release day: can we deploy right now without missing a bank cutoff?

Live: https://rails-kube-cutover-desk.demo.tanglement.ai

All code, schedules and traffic in the app are invented.

## Try it (about three minutes)

1. Open the **ACH origination batch** and press **Review with the model**. You get the model's reading, the scanner's findings with line numbers, and a CronJob manifest.
2. Go to **Release window**. At 15:50 the release is blocked. Press **Run the drill** to kill a batch halfway and rerun it, with and without an idempotency key. Then change "how the batch runs" to a Kubernetes Job and check again.
3. Go to **Rollback**. Try the bad release, the single bad minute, and the quiet night. Ask the model for the on-call note.
4. Go back to the first page and look at database connections: the default numbers fit when idle and run out during a deploy.
5. **Eval** shows how often the scanner is right, and the three cases it is known to get wrong.

## Why it is built this way

- **The model advises, code decides.** The manifest, the release verdict and the rollback decision come from tested rules. The model's proposal is shown next to them; a wrong workload kind is rejected, line numbers that do not exist are thrown out, and concerns the scanner did not find are marked unverified.
- **Numbers in model text are checked.** An on-call note that states a number the data does not contain is withheld.
- **It says when there is no model.** Every answer names the tier that wrote it. With no model, the rest of the app works the same.
- **Overrides leave a trace.** A blocked release needs a written reason, and it lands in the audit log.

## Technical details

- Ruby 3.3, Rails 8.1, Hotwire, SQLite in `/tmp`. One container, non-root, read-only filesystem, `GET /health`.
- `app/services/hazard_scanner.rb`: line-based checks for nine hazard classes. `manifest_builder.rb`: workload kind and YAML (`concurrencyPolicy: Forbid`; `backoffLimit: 0` while a money movement has no idempotency key).
- `release_gate.rb`: for each batch running at the chosen minute, whether it drains, resumes, misses its cutoff or risks a duplicate. `ledger_drill.rb` writes to a real table with a unique index standing in for a bank that honours the key; it does not call anything external.
- `rollback_judge.rb`: canary error rate against twice the baseline (floor 1%), three breaching minutes in a row to roll back, hold under 200 requests a minute.
- `connection_budget.rb`: pods × processes × threads, plus job workers, cron jobs and rollout surge, against the database limit.
- Model calls go to `$LLM_GATEWAY_URL/v1/chat/completions` (220 tokens for a review, 90 for a note).
- Limits: the scanner matches one line at a time, so it misses indirection; the batch times are fixed examples; the manifest is a starting point, not a production chart.

```
bundle install
bin/rails test
bin/rails eval
LLM_GATEWAY_URL=http://localhost:8080 bin/rails db:prepare server
```
