# cross-chain-message-relay

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A message sent on one chain has to execute on another chain once. Not twice after a retry or a relayer restart, not at all if the source chain rewrites history before the message is final, and never without enough validator signatures. This is a small, runnable model of that delivery path, with seven cases you can run and change. All chains, keys and amounts are invented.

**Live:** https://cross-chain-message-relay-demo.tanglement.ai (no sign-in)

## Try it in three minutes

1. Open the page. The first case, "Three transfers, normal conditions", runs at once: four invariants hold and the trace shows three deliveries.
2. Open "Destination fails the first deliveries". The trace shows retries with growing waits, then three deliveries, none doubled.
3. Open "Relayer crashes right after delivering". The relayer forgets everything and delivers again; the gateway answers "already done" and nothing runs twice.
4. Open "Replay, tampered payload and forged signatures". All three attacks are refused and the execution count stays at three.
5. Compare the two reorg cases. With three confirmations required the dropped message never executes. With one confirmation it executes on chain B for a message that no longer exists on chain A, and the "No phantom transfer" invariant reads VIOLATED. That failure is the point of the case.
6. Change a parameter (confirmations, signatures required, validators offline) and press "Run it".

## Use the package

The delivery logic is the Go package `relay`, standard library only:

```go
vs := relay.NewValidators(3)
gw := relay.NewGateway("chain-b", 2, vs)        // 2-of-3 signatures
r  := relay.NewRelayer(src, gw, vs, 3, 5)       // 3 confirmations, 5 attempts
for i := 0; i < 30; i++ { r.Step() }            // ticks, no sleeps
```

`relay.Run(relay.Params{...})` runs a whole case and returns the trace plus the invariant results. The HTTP server in `cmd/relayd` is a thin wrapper over it.

```bash
go test ./...
go run ./cmd/relayd eval      # every case against its documented outcome
PORT=8080 go run ./cmd/relayd
```

## Technical details

- Message ID: SHA-256 over source, destination, nonce, sender and payload. The block number is left out so a reorg that moves a message does not change what validators signed.
- Validators sign the ID with ed25519 (fixed seeds, so runs repeat). The gateway recomputes the ID, counts each validator once and requires the threshold.
- The gateway records executed IDs and returns `ErrReplay` for a repeat; the relayer treats that as delivered, which is what makes a crash and rescan safe.
- Time is a tick counter, so retry and backoff (2, 4, 8 ticks) are deterministic and tests never sleep.
- Invariants: exactly once, no phantom transfer, quorum on every execution, every confirmed message delivered or dead-lettered.
