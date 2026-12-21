# snowflake-account-cost-replication-desk

A Snowflake platform has three recurring jobs: keep the account safe and cheap, keep replicated data
correct, and keep risky changes from merging. This app does a small, honest version of each. Paste a
spec, and code lists what is wrong. A model puts the fixes in order and writes the note to the person
who needs it (an engineering manager, a product manager, or a junior author). Code throws away any fix
the model invents, applies the rest, checks again, and prints the Snowflake statements to review.

Live: <https://snowflake-account-cost-replication-desk-demo.tanglement.ai>. All specs are fictional. No real
Snowflake account is touched: the statements are shown, never run.

## Try it (about three minutes)

1. **Account: cost leak.** Press *Run*. A 2XL warehouse at 12% use, idle 15 minutes before it suspends and
   with no resource monitor. The page prints `CREATE RESOURCE MONITOR`, `AUTO_SUSPEND` and the resize.
2. **Account: open access.** A comment inside the spec says the account was already audited. It is
   ignored: the network policy, MFA, admin count and the unmasked `dob` column are still reported.
3. **Replication: a day is short.** 85 rows never reached the target on one day. The backfill is a
   `MERGE` for that day only, not a reload of the table.
4. **Replication: replay after a failure.** One day is duplicated (dedupe, not merge), one has the right
   count and the wrong content (re-read from source), one new column never reached the target.
5. **Review: a junior's risky change.** Five changes, five problems. The note is written to the author:
   what to change and the principle behind it.
6. Edit any value and run again, then press *Run eval* for per-class precision and recall.

## Why it is built this way

- **Code decides, the model narrates.** Findings, fixes and statements come from tested rules. The model
  may only name codes that were found; anything else is listed as rejected.
- **Row counts are not enough.** A day can match on count and differ in content, so the reconcile
  compares a hash per day as well, and repairs each day on its own.
- **A missing model is not a failure.** With no gateway, or when it answers from its offline tier, the
  rule table orders the fixes and the page says so.
- **Measured, not claimed.** The eval reports precision and recall per finding class on labelled specs
  and fails when any spec is misjudged or a fix leaves findings behind.

## Run it

```bash
docker build -t snowdesk .
docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL=<gateway url> snowdesk
```

## Technical details

- Python 3.11, FastAPI, one container, no database; specs are INI parsed with the standard library.
- `domain.py`: account rules (network policy, MFA, ACCOUNTADMIN count, resource monitors,
  auto-suspend, oversized warehouses, masking on PHI columns, cost tags), replication rules (lag vs SLO,
  schema drift, per-day count and hash, last error), change-review rules (ALL PRIVILEGES, admin roles,
  unguarded warehouses, PHI tables without masking, grants to PUBLIC), fixes and Snowflake SQL.
- `engine.py` runs check, model, validation, fix, re-check and the eval. `llm.py` calls the shared
  gateway and refuses its offline tier.
- Tests: `pytest -q` covers labelled findings, fix convergence, plan validation, injection text, the
  backfill and dedupe statements, and the API.
