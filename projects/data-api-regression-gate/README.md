# data-api-regression-gate

An API generated from a database schema changes the moment the schema does. A tidy-up migration can
slow every list request, show one customer another customer's rows, or break a client, and the diff
looks harmless. This app applies a change to a real Postgres with row level security and a real
PostgREST, replays client requests before and after, and blocks the change when something customers
would notice has moved. A model then explains the cause, proposes one SQL fix and drafts the update;
the gate applies the fix and replays everything to prove or reject it.

Live: <https://data-api-regression-gate.demo.tanglement.ai>. All data is fictional.

## Try it (about three minutes)

1. **Recreate the report view with a new column** → *Run the gate*. Blocked: access. The new view
   returns other organisations' tickets, because a plain view skips the caller's row policy.
2. **Explain and fix.** Read what the model proposed and what the replay said about it. If its fix
   is refused or fails, a hand-written rule fix is shown and labelled as such.
3. **Drop an index that looks redundant.** Blocked: latency, with p50 and p99 before and after and
   the query plan.
4. **Rewrite the ticket row policy**, then *Explain and fix*. The small model tends to hand back the
   slow expression; the replay rejects it, which is the point of the gate.
5. **Add a nullable assignee column.** Safe to ship.
6. The table at the bottom shows the gate's verdicts on all five labelled changes, run at start-up.

## Why it is built this way

- **Real components.** Access rules and query plans are Postgres behaviour. A mock would only
  repeat what its author already believed.
- **Code decides, the model explains.** The verdict comes from measured requests. The model's SQL
  counts only after the replay passes with it applied.
- **Honest labels.** The page names the model and tier that answered, and says when none did.

## Run it

```bash
docker build -t data-api-gate .
docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL=<gateway url> data-api-gate
docker run --rm data-api-gate python -m apigate.evaluate
```

Without `LLM_GATEWAY_URL` the gate works the same and the page shows only the rule fix.

## Technical details

- One container: Postgres 17, PostgREST 13, a FastAPI app and a static page. The cluster is created
  at start in a temporary directory; nothing persists.
- Callers: `anon`, and two agents of different organisations with HS256 JWTs carrying `org_id`.
  PostgREST switches to the role in the token; policies read the claim.
- Gate rules (`verdict.py`): **access** when a response gains rows of another organisation or a
  refused caller gets data; **breaking** on a new error status, a missing field or different rows;
  **latency** when p50 doubles, or p99 doubles with p50 up by half (at least 2 ms either way). On a
  small shared host p99 alone is too noisy to block a change; p50 and p99 are both reported.
- 100 timed requests per workload entry after 15 warm-ups, one client, on a shared small host.
  The numbers show direction and size of a regression; they are not a load test.
- After each run the change is reverted and the schema compared with its starting fingerprint; any
  difference rebuilds the schema. Runs are serialised.
- The model's prompt carries the measured findings, the schema and only the runbook entries that
  match the kind of finding. The small fallback model still gets some wrong; the replay catches it.
- Model SQL (`advise.py`) is limited to a single index, view, policy or column rename statement, run
  as the schema owner (not a superuser) with a 3 second statement timeout.
- Not covered: writes, RPC functions, embedded resources, concurrent load, online migration locks.
- Tests: `pytest -q`. The end-to-end test needs `postgrest` and Postgres on the machine; the image
  runs the same check with `python -m apigate.evaluate`.
