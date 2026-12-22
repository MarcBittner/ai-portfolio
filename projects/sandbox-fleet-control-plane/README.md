# sandbox-fleet-control-plane

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://sandbox-fleet-control-plane-demo.tanglement.dev

![sandbox list after a hung sandbox was restarted](docs/screenshot.png)

AI agents that change data pipelines need a safe, separate place to run. This control panel creates those places, restarts the ones that hang, stops the idle ones, blocks dangerous network calls and rolls out a new software image a little at a time. The machines and tenants are invented and simulated; the rules that decide what happens are real code.

## Try it

1. On the first sandbox press **Write file**, **Stop**, then **Resume**. The file comes back and the message shows a matching checksum.
2. Press **Hang**, then **+1 min**: the missed heartbeat restarts it. Press **+10 min**: idle sandboxes are saved and stopped.
3. Press **Reset**, then **Reach metadata IP**: the call is denied.
4. Under **Incremental image rollout** pick `2026.12.3-open-net` and press **Run evals and start canary**: blocked. Pick `2026.12.4-leaky`, start it and press **Bake stage and advance**: rolled back.
5. Pick `2026.12.2`, start it and press **Bake stage and advance** until it reads **promoted**.

## Why it is built this way

- The clock is simulated, so idle and failure rules can be tried in seconds and tested exactly.
- A new image must pass checks before any sandbox runs it, then is watched at 5%, 25% and 100%, with automatic rollback.
- The cloud metadata address is always blocked, even when an image leaves outbound traffic open.
- Buttons, JSON API and agent tools call the same actions, so an agent can do nothing a person cannot.

## Technical details

- TypeScript on Node.js 20 with a single page front end; state is in memory, one fleet per visitor.
- `POST /api/actions/<name>`, `GET /api/state` (the `x-session` header selects the fleet), MCP at `POST /mcp`, `GET /health`.
- `npm test` covers snapshot restore, quotas, idle and hang handling, host loss, blocked addresses, rollout outcomes and the API with MCP. `npm run eval` checks every image against its expected verdict.
- Not included: real virtual machines or containers, real network filtering, persistence, sign-in, infrastructure code.

```sh
docker build -t sandbox-fleet-control-plane . && docker run -p 8080:8080 sandbox-fleet-control-plane
```
