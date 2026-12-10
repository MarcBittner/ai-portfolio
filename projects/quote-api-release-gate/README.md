# quote-api-release-gate

A team that ships small changes every day needs to know which small change is not small. In an
insurance quoting API, a tidy-up can quietly change a premium, show one agency another agency's
quotes, break a client or slow every list. This app applies a change to a real Postgres with row
level security and a real PostgREST, replays client requests before and after, and blocks the
change when something a customer would notice has moved. A model then explains the cause, proposes
one SQL fix and drafts the update; the gate applies the fix and replays everything to prove or
reject it.

Live: <https://quote-api-release-gate.demo.tanglement.ai>. All data is fictional.

## Try it (about three minutes)

1. **Refactor the premium calculation** → *Run the gate*. Blocked: data. Every request still returns
   200 with the same fields, but premiums have moved.
2. **Explain and fix.** Read what the model proposed and what the replay said about it. If its fix
   is refused or fails, a hand-written rule fix is shown and labelled as such. The small model
   tends to drop the rounding; the replay rejects that, which is the point of the gate.
3. **Recreate the report view with a new column.** Blocked: access. The new view returns other
   agencies' quotes, because a plain view skips the caller's row policy.
4. **Drop an index that looks redundant.** Blocked: latency, with p50 and p99 before and after and
   the query plan.
5. **Add a nullable underwriter note column.** Safe to ship.
6. The table at the bottom shows the gate's verdicts on all six labelled changes, run at start-up.

## Why this fits a team that ships often

- A contract test that checks only status codes and field names passes a wrong premium. Comparing
  values on replayed requests does not.
- The verdict is a yes or no with the evidence beside it, so a reviewer can act without being the
  database expert.
- **Code decides, the model explains.** The model's SQL counts only after the replay passes with it
  applied, and the page names the model and tier that answered.

## Run it

```bash
docker build -t quote-api-gate .
docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL=<gateway url> quote-api-gate
docker run --rm quote-api-gate python -m quotegate.evaluate
```

Without `LLM_GATEWAY_URL` the gate works the same and the page shows only the rule fix.

## Technical details

- A variant of [data-api-regression-gate](../data-api-regression-gate) with an insurance quoting
  schema and a value-level diff.
- One container: Postgres 17, PostgREST 13, a FastAPI app and a static page. The cluster is created
  at start in a temporary directory; nothing persists.
- Callers: `anon`, and two insurance agents of different agencies with HS256 JWTs carrying
  `agency_id`. PostgREST switches to the role in the token; policies read the claim.
- Gate rules (`verdict.py`): **access** when a response gains another agency's rows or a refused
  caller gets data; **breaking** on a new error status, a missing field or different rows; **data**
  when the same rows come back with different values; **latency** when p50 doubles, or p99 doubles
  with p50 up by half (at least 2 ms either way).
- 100 timed requests per workload entry after 15 warm-ups, one client, on a shared small host.
  The numbers show direction and size of a regression; they are not a load test.
- After each run the change is reverted and the schema, including view definitions, compared with
  its starting fingerprint; any difference rebuilds the schema. Runs are serialised.
- Model SQL (`advise.py`) is limited to a single index, view, policy or column rename statement, run
  as the schema owner (not a superuser) with a 3 second statement timeout.
- Not covered: writes, RPC functions, embedded resources, concurrent load, online migration locks.
- Tests: `pytest -q`. The end-to-end test needs `postgrest` and Postgres on the machine; the image
  runs the same check with `python -m quotegate.evaluate`.
