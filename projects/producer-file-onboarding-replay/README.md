# producer-file-onboarding-replay

**Live:** https://producer-file-onboarding-replay.demo.tanglement.ai

Every insurance carrier sends its producer (agent) file in its own shape: different column names, different product codes, different words for a contract level. Get one translation wrong and agents are paid at the wrong rate, or not paid at all.

Here the raw rows go into an event log and a mapping turns them into one clean model. When the mapping changes, the log is replayed first as a dry run: you see which records are released, which would break and how much commission moves, before anything goes live. All carriers, people and numbers are invented.

![The first screen: a rushed mapping has records on hold and the fix is previewed](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on **Granite Mutual**, onboarded in a hurry: four records on hold and five sales that cannot be paid. The fix is already previewed: three records released, and every commission that changes is listed.
2. Press **Publish and replay**. The numbers at the top update from the same raw rows.
3. Press **Try a wrong mapping** (the id and upline columns swapped). It is refused, and the page names each record it would have broken.
4. Press **Rebuild from the log**: the checksum matches the live records.
5. Open **Cedar Life & Health**, a new carrier, and press **Draft mapping from this file**. Each choice is marked as coming from the model or from the rules. Preview, then publish.
6. Press **Run the gate eval**.

## Why it is built this way

- **Keep the raw rows.** A mapping fixed next month can still be applied to what arrived today.
- **A mapping change is a release.** It is previewed against the live one, it needs a named approver, and it may not turn a working record into a held one.
- **Money changes are shown, not guessed at.** No check can know that level 2 means senior agent. A person can, if the effect is in front of them.
- **The model drafts, code decides.** A column the model picks is kept only if its values look like that field. Words the rules already know are not left to the model. The date format is read from the data.
- **The next carrier is data.** A new file shape needs a mapping, not new code.

## Run it

```bash
cd projects/producer-file-onboarding-replay
go run ./cmd/onboard          # http://127.0.0.1:8080
go test ./...
go run ./cmd/onboard eval
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to have a model draft mappings. Without it the rules do the drafting and the page says so.

## Technical details

Go standard library only, one static binary, one page of plain JavaScript.

| Part | Where |
|---|---|
| Projection, diff, publish gate, event log | `internal/onboard/onboard.go` |
| Model draft and the checks on it | `internal/onboard/draft.go` |
| Labelled gate eval | `internal/onboard/eval.go` |
| HTTP API, one private log per visitor | `internal/server/server.go` |

- A view is a pure function of raw rows, sales and a mapping, so replaying it twice gives the same checksum.
- The live mapping for a carrier is whatever its last `mapping.published` event says.
- A carrier's first mapping must read at least three rows in four cleanly. Later ones must not hold any record that is clean today.
- The eval runs correct and deliberately broken mappings through the gate and reports each kind separately.
- The log is in memory and resets when the service restarts. A real deployment would put it in a database and run replays as durable jobs.
