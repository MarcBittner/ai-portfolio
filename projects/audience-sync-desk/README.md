# audience-sync-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://audience-sync-desk-demo.tanglement.dev

![audience sync desk with a first-draft worker failing four checks](docs/screenshot.png)

A marketing team picks an audience from its customer list and sends it to an ad channel. The sync takes a while, and things go wrong during it: a reply times out, a worker crashes, someone opts out, the rule is edited. This desk shows whether the channel ends up holding exactly the right people, for a first-draft worker and for the same worker after review. All people and events are invented.

## Try it

1. Open the page. A sync has already run with **First draft by a coding agent** and all four boxes ticked. All four checks read **FAIL**, and the headline says how many people in the channel are wrong.
2. Press **Repair drift**. Missing people are added and unwanted ones removed. **Idempotency** stays **FAIL**, because an upload that was counted twice cannot be taken back.
3. Set **Sync worker** to **After review** and press **Run sync**. All four checks read **PASS**.
4. Set **Sync worker** back to **First draft by a coding agent**, leave only **Worker crashes** ticked and press **Run sync**. Only **Data correctness** fails: 100 people are missing.
5. Open **First draft: draft.go** and **After review: reviewed.go** to compare the two workers.

## Why it is built this way

- The four checks compare what the channel holds with what the current rule and opt-outs say it should hold. They do not trust the worker's own account.
- Faults happen at fixed batches, so a failure can be repeated exactly and tested.
- The page shows the same source files the program was built from, so the code on screen is the code that ran.
- A batch key makes a retry safe, but not a crash or a rule edit. The reviewed worker also records who the channel confirmed.

## Technical details

- Go 1.22, standard library only. JSON API (`POST /api/runs`) and a plain HTML and JavaScript page, both in one binary.
- `internal/sync` holds the audience rules, the simulated channel, both workers and the checks. `internal/web` serves them.
- No state between requests. Every run starts from the same 12,000 generated contacts.
- Tests: the reviewed worker passes every check for every audience and channel, the draft fails every check, each fault alone trips the expected check, repair restores membership, and the HTTP routes answer. CI runs gofmt, vet and `go test -race`.
- Not included: a real message queue, database or ad platform API. Concurrency is modelled as a fixed order of events (a late batch after a rule edit), not as parallel processes. The opted-out list is held in memory.

```sh
docker build -t audience-sync-desk . && docker run -p 8080:8080 audience-sync-desk
```
