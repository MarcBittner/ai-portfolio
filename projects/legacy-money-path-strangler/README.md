# legacy-money-path-strangler

A small Go service for one hard job: retiring an old booking and checkout API, slice by slice, without changing what any customer is charged by accident. It has four parts, each with a live demo: replay recorded traffic through old and new, retry a payment and watch the card, get a sequenced migration plan, and put agent-written payment code through a gate that code owns.

Live: https://legacy-money-path-strangler.demo.tanglement.ai

## Try this (about three minutes)

1. **Replay.** Thirteen recorded requests ran through the old service and the new one. Q1 and Q3 differ by one cent: the old code adds floats and truncates, the new one sums integer cents and rounds tax half-up per line. Q5 is a fractional yen amount the old code accepted and the new one refuses. R2 matches on the amount but renames the field a native client reads, so it is marked a contract break.
2. **Retry a payment.** The phone times out and sends the same payment twice. Send it through *legacy only* and the card is charged twice and reconciliation flags it. *Shadow* keeps serving the old answer and shows what the new service would have done. *New service* charges once.
3. **Plan.** Eight legacy endpoints ordered by code: lowest money risk first, busiest first, never before a dependency. Each slice lists its gate and a route flag that sends it back to legacy. Press *Write the sequencing note*: the shared model writes it, and a reply that quotes a slice id or number the code did not produce, or leaves out the true first and last slice, is thrown away and replaced by a labelled template.
4. **Review agent code.** Sample A uses a float for money and charges with no retry guard: *discard*, because patching keeps the same design. B is sound but drops the charge error: *patch*. C is clean, including a harmless float that is not money: *review*. Edit the code or paste your own Go.
5. **Eval.** The labelled cases CI runs, with a clean control and the model-reply guard.

## Why it is built this way

Where money moves, the rules are exact, so code owns them: integer minor units, one charge per idempotency key, a reconciliation check against processor records, and a parser-based gate for agent output. A model is used only for wording, it can cite only what the code found, and the page says which model answered. The migration is a strangler: shadow traffic first, one endpoint at a time, with a kill switch per slice. All data is synthetic.

## Run it

```
./run.sh serve   # http://localhost:8080
./run.sh eval
./run.sh test
```

## Technical details

- Go 1.22, standard library only; the UI is one embedded HTML file. Container is distroless, non-root, listens on `$PORT`, `GET /health`.
- `internal/legacy` (float dollars, `math.Floor` totals, charge on every call) and `internal/modern` (int64 minor units, per-line half-up tax, idempotency-key map, `ToV1` projection of the old response body).
- `internal/replay` classifies each case as match, rounding, double-charge, stricter or contract-break and runs the legacy, shadow and modern routes; `internal/plan` orders endpoints by risk, traffic and dependencies and rejects cycles.
- `internal/review` uses `go/parser` to find MP-1 (float money, `ParseFloat`), MP-2 (charge before any idempotency check in the function), MP-3 (charge error dropped). MP-1 or MP-2 means discard; MP-3 alone means patch.
- `internal/llm` posts to the shared gateway (`LLM_GATEWAY_URL`), retries a busy lane, validates every number and `[ID]` against the facts, and falls back to a labelled template.
- CI: `gofmt`, `go vet`, `go test -race ./...`, `go run ./cmd/strangler eval` (replay 13/13, review 3/3, clean control, 3 bad model replies rejected).
