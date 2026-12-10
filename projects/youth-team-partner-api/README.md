# youth-team-partner-api

An outside app wants a youth team's schedule, scores and roster, and the roster is children. This is the platform side of opening that up to partners: a GraphQL API that gives each app only what the team agreed to, a rate limit per install, a way to retire a field without breaking anyone, webhooks a partner can trust, an audit trail, and a way to turn partner requests into a roadmap.

**Live:** https://youth-team-partner-api.demo.tanglement.ai (fictional teams, players and apps)

## Try this (about 3 minutes)

Leave **Game Day Texts** selected and press the eight buttons in order.

1. **Review what the app asks for.** A reminder app asks to postpone games and read fee payments. A model reads its description and picks what it needs; the extra boxes are unticked.
2. **Install and query.** The query returns games with the lineup and guardian phones, for this team only.
3. **Try to get more.** A query for fee payments is refused, naming the missing scope. Pick the other samples in the list: another team's game is "not found", and a nested query is rejected on cost before it runs.
4. **Flood it.** Fifteen requests in a second and a half: the first ten are answered, the rest get 429 with a Retry-After.
5. **Retire a field.** The old `Game.location` field still answers, but the response says it is deprecated, carries `Deprecation` and `Sunset` headers, and the platform lists every install still calling it.
6. **Break the webhooks.** The receiver times out after doing the work, so retries apply events twice. Tick the box to ignore repeated event ids and deliver again.
7. **Edit the audit log.** One row is changed behind the app's back; verification names the row.
8. **Triage a partner request.** Plain English is matched to something already shipped or to a gap, and gaps are ranked by partners asking per week of work.

## Why it is built this way

- **Scopes are checked on fields, not routes.** In GraphQL one request can reach anything, including through aliases and fragments, so the check sits where the data is resolved. Guardian contact details are their own scope, because a scoreboard has no reason to see a parent's phone number.
- **Cost is computed before execution.** A short query can ask for 125,000 fields.
- **The team is not a query argument.** Resolvers are only ever handed one team's data.
- **Rate limits are per install, and every 429 says when to retry.** One partner's runaway loop cannot slow another team on game day.
- **Fields are retired, not removed.** A deprecated field keeps working until its sunset date, every call is counted per install, and the people to contact are a query, not a guess.
- **The model reads, code decides.** It can only choose from scopes and roadmap ids that exist. Anything else is rejected, rules answer instead, and the page says so.
- **Delivery is at least once.** Duplicates are expected, so event ids are stable and the receiver deduplicates.

## Technical details

Python 3.11, FastAPI, graphql-core. State is in memory, one workspace per visitor. The rate limit is a token bucket (burst of 10, then 30 a minute per install); the "Flood it" step runs it on a simulated clock so the result is the same every time, while `/graphql` uses the real clock. Deprecations come from the schema's `@deprecated` directive, read with a type-aware visitor so aliases and fragments are caught. Webhook delivery runs on a simulated clock so each fault produces the same log. The audit trail is a SHA-256 hash chain; it shows that a row was edited, and a real deployment would also store the head hash somewhere the writer cannot reach.

```bash
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8080
```
