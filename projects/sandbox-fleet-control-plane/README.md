# Agent sandbox fleet control plane

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

AI agents that change data pipelines need somewhere safe to run. This is a small control plane for those sandboxes, written in TypeScript on Node.js.

- **Lifecycle:** create, snapshot, stop, resume, with per-tenant quotas and host capacity limits.
- **Idle, liveness and recovery:** idle sandboxes are snapshotted and stopped; hung or over-memory ones restart from their last snapshot and are quarantined after three restarts; a lost host's sandboxes move.
- **Developer tooling:** image evals, and an incremental rollout (5%, 25%, 100%) that evals can block and canary health can roll back.
- **Infrastructure configuration:** versioned images, delta snapshots checked by digest, and an egress allowlist that always blocks the cloud metadata address.
- **Agent access:** the same actions as a JSON API and as MCP tools.

The sandboxes, hosts and clock are simulated: nothing here boots a virtual machine or filters real packets. The rules that decide what happens are real, tested code. State is kept in memory per visitor.

## Try it

1. Write a file in a sandbox, stop it, resume it: the file returns.
2. Hang a sandbox and advance one minute; advance ten minutes to see idle stop.
3. Roll out `2026.12.3-open-net`, then `2026.12.4-leaky`, then `2026.12.2`.

## Technical details

```bash
npm install
npm test        # unit and HTTP tests
npm run eval    # every image against its expected eval verdict
npm run build && npm start   # http://localhost:8080
```

| Route | Purpose |
|---|---|
| `GET /api/state` | fleet, rollout and events (`x-session` header selects the fleet) |
| `POST /api/actions/<name>` | one lifecycle, network or rollout action |
| `POST /mcp` | `initialize`, `tools/list`, `tools/call` |
| `GET /health` | liveness |

Canary health is measured on probe sandboxes running the candidate image, so a 5% stage is judged even when the fleet is too small to receive one.
