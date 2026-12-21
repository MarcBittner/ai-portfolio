# Growth reporting hub

A small multi-tenant app for a mobile growth-marketing team. It shows three things end to end:

1. **Reports** for the client's apps: cross-channel performance (spend, installs, cost per install, trials, paid subscriptions, revenue, ROAS) grouped by channel, app, creative or day, a spend history with a projection to month end, and a read-only **share link** that can hide revenue.
2. **Creative management**: concepts with assets, tags and ad copy; a **large-file upload** that goes up in pieces, survives a dropped connection and is checksummed on the server; a **team-folder sync** that imports new files and updates changed ones; and an AI helper that drafts tags and ad copy, with every line checked by code before it can be accepted.
3. **Integrations**: five scripted feeds (ad networks, an attribution partner, two app stores) with run history, retries with doubling waits, partial-pull detection and a health state per feed.

Access is scoped by client: pick the other client in the corner and its apps, concepts and assets are no longer reachable. The same data is also offered to AI tools through a small MCP endpoint.

## Try it

1. Reports: group by *creative*, create a share link with revenue hidden, open it.
2. Creative: click *Upload a 24 MB file, drop the connection halfway*, then *Sync folder now*, then *suggest tags and copy* on an asset and accept the lines that pass.
3. Integrations: click *Run now* on the attribution partner and read the retry waits; the iOS store feed shows an expired credential.

All data is synthetic and the integrations answer from a script, not from real ad accounts.

## Technical details

- Node 22, TypeScript, Express. GraphQL API (`graphql` + `graphql-http`) at `/graphql`; React front end bundled with esbuild.
- Client scope comes from the `x-client` header and is enforced in the report, concept, sync and upload resolvers (`src/reports.ts`, `src/schema.ts`). Share tokens store the scope they were created in.
- Projection: least-squares line over the last 28 days of daily spend, 90% band from the residual spread (`src/reports.ts`).
- Upload: `PUT /upload/:id?offset=N`, 256 KB chunks, in-order only (409 returns the expected offset), incremental SHA-256, 150 MB cap, bytes are hashed and discarded (`src/creative.ts`).
- Integrations: deterministic outcome scripts per feed; retry up to 4 attempts with 1 s, 2 s, 4 s waits (recorded, not slept); 401 is not retried; under 90% of expected rows is `PARTIAL` (`src/integrations.ts`).
- Copy helper: calls the shared model gateway if `LLM_GATEWAY_URL` is set and says which model answered; otherwise fixed templates. Lines over 90 characters or with banned claims are rejected before they are saved (`src/copy.ts`).
- MCP: `POST /mcp` JSON-RPC with `tools/list` and `tools/call` for `get_performance`, `get_spend_projection`, `list_integrations`, scoped by `x-client` (`src/mcp.ts`).
- State is in memory and rebuilt on start. `GET /health` returns 200.
- Tests: `npm test` (node:test), `npm run typecheck`, `npm run build`.
