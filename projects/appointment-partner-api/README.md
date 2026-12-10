# appointment-partner-api

An outside app wants into a salon's appointment book. This is the platform side of that: a GraphQL API that gives each app only what the business agreed to, webhooks a partner can trust, an audit trail, and a way to turn partner requests into a roadmap.

**Live:** https://appointment-partner-api.demo.tanglement.ai (fictional businesses and apps)

## Try this (about 3 minutes)

Leave **Reminder Bot** selected and press the six buttons in order.

1. **Review what the app asks for.** A reminder app asks to read sales and change appointments. A model reads its description and picks what it needs; the extra boxes are unticked.
2. **Install and query.** The query returns appointments with client names and phones, for this business only.
3. **Try to get more.** A query for sales is refused, naming the missing scope. Pick the other samples in the list: another business's appointment is "not found", and a nested query is rejected on cost before it runs.
4. **Break the webhooks.** The receiver times out after doing the work, so retries apply events twice. Tick the box to ignore repeated event ids and deliver again.
5. **Edit the audit log.** One row is changed behind the app's back; verification names the row.
6. **Triage a partner request.** Plain English is matched to something already shipped or to a gap, and gaps are ranked by partners asking per week of work.

## Why it is built this way

- **Scopes are checked on fields, not routes.** In GraphQL one request can reach anything, including through aliases and fragments, so the check sits where the data is resolved.
- **Cost is computed before execution.** A short query can ask for 125,000 fields.
- **The tenant is not a query argument.** Resolvers are only ever handed one business's data.
- **The model reads, code decides.** It can only choose from scopes and roadmap ids that exist. Anything else is rejected, rules answer instead, and the page says so.
- **Delivery is at least once.** Duplicates are expected, so event ids are stable and the receiver deduplicates.

## Technical details

Python 3.11, FastAPI, graphql-core. State is in memory, one workspace per visitor. Webhook delivery runs on a simulated clock so each fault produces the same log. The audit trail is a SHA-256 hash chain; it shows that a row was edited, and a real deployment would also store the head hash somewhere the writer cannot reach.

```bash
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8080
```
