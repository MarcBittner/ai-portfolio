# Claim audit app with a canary release console

A small health-plan payment-integrity app, built the way a team ships on a shared data platform: the feature, the governed data layer it reads through, and the release path that keeps it accountable in production.

## Try it (about 3 minutes)

1. **Review queue.** Four claims are flagged by code (a duplicate, an unbundled lab panel, too many therapy units, a level-5 visit with 9 minutes on record). Each shows why and how much is at risk. Press *Uphold* on one: recoverable money moves only when a person decides.
2. **Platform data.** Press *Read claim lines* (exposed), then *Read network status* (not exposed). The app does not work around the missing field; it records a gap for the platform team, once.
3. **Ship and roll back.** Deploy `v1.5.0`, widen traffic twice. At 25% it breaches the error and latency limits and halts. Press *Roll back*. Then deploy `v1.5.1` and take it to 100%.

## Why it is built this way

- Data access goes through one small abstraction with named datasets and exposed fields, so a missing field becomes a visible request, not a quiet workaround.
- Findings are produced by plain rules with a stated reason; the human decision is the only thing that counts toward recovery.
- A release widens traffic only if the previous step held its limits. A halted deploy has exactly one way out, rollback, and the log says what happened.

All data is synthetic and the metrics are scripted, so every run behaves the same.

## Technical details

TypeScript on Node (no framework), React front end bundled with esbuild, per-session in-memory state, `GET /health`. Tests: `npm test` (rules, platform gap, release state machine, API walk). Dockerfile builds and serves on `$PORT`.
