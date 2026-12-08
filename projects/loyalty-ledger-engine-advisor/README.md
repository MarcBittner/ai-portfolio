# loyalty-ledger-engine-advisor

![the analysis page listing five findings](docs/screenshot.png)

An append-only loyalty-points ledger with an advisor on top. Points are earned, burned, expire after 365 days and can be reversed. The balances and tiers members see are a stored projection of that log. The advisor replays the log, finds where the projection or the log is wrong, drafts the corrective entry as a diff, checks how much it would touch, and asks a model to explain it in plain words. Nothing is applied without an approval.

**Live:** https://loyalty-ledger-engine-advisor.demo.tanglement.ai · all data is generated and fictional.

## Try this (about three minutes)

1. **Analyze.** Press "Analyze the ledger". Five findings appear, found by replaying 4,363 entries for 149 members.
2. **A double credit.** Open "The same order was credited twice". The diff is one `reverse` entry of -800 and the balance going from 1900 to 1100.
3. **The gate.** Press Apply before approving. It is refused and the refusal is in the audit list.
4. **Ask the model.** Press "Ask the model to explain". The page says which model answered; every number in its answer is checked against the computed ones, and an answer with an unknown number is replaced by rule-written text and says so.
5. **Approve and apply.** The corrective entry is appended to the log, the member is re-projected, and the finding disappears from a fresh replay.
6. **Blast radius.** Open "Stored tiers are out of date". It touches 12 members and the limit is 10, so it cannot be approved. Split it into two change sets and apply both.
7. **Storage.** The Storage tab sizes three key-value layouts for 5 million members and asks the model which one to pick.
8. **Eval.** The Eval tab scores the advisor against a hand-written answer key, including five look-alike members that must not be flagged.

## Why it is built this way

- Code decides, the model narrates. Balances, expiries, duplicates and the blast radius come from a replay that is tested to exact numbers. The model only phrases.
- The log is the truth and is never edited: a fix is a new entry (`reverse`, `expire`, `void`), the way a real points ledger is corrected.
- Server-rendered HTML and a small hand-written script. No framework, no build step, no dependencies beyond the Go standard library.
- Reads come from mapped pages: the store is a checksummed, length-prefixed log that is appended through the file and scanned through `mmap`.
- A change that touches more than 10 members or 5,000 points is blocked, however well explained.

## Run it locally

```bash
cd projects/loyalty-ledger-engine-advisor
go run ./cmd/ledgerd            # http://127.0.0.1:8080
go run ./cmd/ledgerd eval       # prints the score table, exits 1 if the gate fails
go test -race ./...
```

Set `LLM_GATEWAY_URL` to turn on the model explanations. Without it everything else is identical and the explanations are written by rules.

## Technical details

- **Stack:** Go 1.22, standard library only. `html/template` pages, one CSS file, one 30-line script. No database; the ledger is a file in `/tmp`.
- **Entry** (`internal/ledger/entry.go`): `id, day, kind, member, points, ref, key`. `points` is the signed effect on the balance. Frame on disk: `[len u32][crc32 u32][payload]`, 49 bytes on average.
- **Store** (`store.go`, `mmap_linux.go`): `Append` writes through the file and remaps; `Scan` walks the mapped bytes and fails on a checksum mismatch. Other platforms read the file into memory instead.
- **Replay** (`lots.go`, `replay.go`): points live in lots that expire 365 days after the earn; a burn drains the soonest-expiring unexpired lot first. A reversal is valid only if it names an existing earn or burn of the same member, not already reversed, with the exact opposite amount. Tiers come from the last 365 days of earning: silver 1,000, gold 5,000, platinum 15,000.
- **Checks** (`internal/advisor/findings.go`): stored balance against replay, duplicate earn (same member and order key), orphan reversal, lot past expiry with no expire entry, stored tier against earning. Each yields entries to append, the projection patch and a blast radius.
- **Apply:** approval must be on record, the change must be inside the limits, then entries are appended and only the touched members are re-projected. Every decision and refusal is in the audit list.
- **Seed** (`seed.go`): 140 generated members from a fixed random seed plus nine hand-built members: four with a defect, five look-alikes (a reversed order, two real orders of equal size, points expiring the day after the as-of date, a 5,800-point legitimate burn, a refunded burn). The stored projection gets a 300-point drift and 12 stale tiers.
- **Storage model** (`capacity.go`): three layouts for 5,000,000 members at 48 events a year over five years, using the measured average frame size and stated constants (4,096-byte pages, 12-byte keys, 16 bytes per-key overhead, 32-byte segment header, 24-byte snapshot). These are arithmetic, not measurements of a real engine.
- **Model** (`internal/llm`, `narrate.go`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`, 60 tokens, the visitor address passed on. Tier `offline`, a busy gateway or an error falls back to the rule text. The shared gateway's tier label is shown on the page.
- **Eval** (`eval.go`, `answerkey.json`): per-class found, false alarms, missed and exact fix; look-alike members flagged; the approval and blast gates; closure (apply every fix, the ledger is clean); six canned model answers through the number checker. The data and the key are written in this repo, so this is a regression gate on the rules, not an accuracy claim.
- **API sketch** of how the same checks would sit in a service:

```go
type Ledger interface {
    Append(ctx context.Context, e Entry) (id uint64, err error) // idempotent on (member, key)
    Replay(ctx context.Context, member uint32, asOf int32) (MemberState, error)
    Verify(ctx context.Context, p Projection) ([]Finding, error)  // what this demo's analysis does
}
```

- **Routes:** `GET /health`, `/`, `/analysis`, `/finding/{id}`, `/capacity`, `/eval`, `/audit`; `POST /finding/{id}/approve|apply|split`, `POST /reset`; `GET /api/explain?finding=`, `/api/capacity-advice`.
- **Limits:** one shared ledger per server; `reset` restores it. Applying is simulated against the in-memory projection; a restart rebuilds everything.
