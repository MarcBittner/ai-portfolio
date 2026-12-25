BACK 4

6 of 10 projects have no false line. A browser was used: Chromium, on all ten live addresses.

Reviewed: `claude/readme-w2-17-kwjt90` at `ebb062fd`.

| Project | False lines | Vague lines | Try it | Check |
|---|---|---|---|---|
| airgap-gitops-promotion-desk | 0 | 1 | walked: ok | 2 picture faults |
| chain-node-upgrade-gate | 0 | 0 | walked: ok | 2 picture faults |
| lookalike-takedown-pipeline | 0 | 1 | walked: ok | 2 picture faults |
| platform-decision-record-desk | 0 | 1 | walked: ok | 2 picture faults |
| pos-sync-proof-desk | 1 | 2 | walked: ok after Reset | 2 picture faults |
| wallet-ops-agent-desk | 0 | 1 | walked: ok after Reset demo, slow | 2 picture faults |
| audience-sync-desk | 1 | 0 | walked: ok | 2 picture faults |
| multicloud-guardrail-adoption | 1 | 1 | walked: ok after Reset sample data | 2 picture faults |
| airgap-gpu-storage-desk | 1 | 0 | walked: ok after Reset demo | 2 picture faults |
| live-game-stream-desk | 0 | 2 | walked: ok | 2 picture faults |

The check exits 1 for all ten. In each, `docs/main.webp` and `docs/after.webp` do not exist, so both README pictures are dead links and could not be looked at. `docs/claims.md` calls them pending. The check also reports 403 for github.com addresses; this network refuses them, so I do not count those as faults.

## Findings

FALSE

- `projects/pos-sync-proof-desk/README.md:31` | FALSE | "Three groups with different faults in their exports" | Two groups have faults. Harbor Taverns is "two bars, clean exports" on the page, and none of its venues has a fault set (`internal/posdesk/gen.go:25-26`).
- `projects/audience-sync-desk/README.md:35` | FALSE | "A log of the run, batch by batch" | The log stops naming batches after the fifth. The live page says 1873 people in batches of 100, which is 19 batches, then goes from "Batch 5 sent" to "Main sync finished" (`internal/sync/run.go:88,110`).
- `projects/airgap-gpu-storage-desk/README.md:10` | FALSE | "creates the storage from a reviewed file" | Nothing is reviewed. A change becomes a new revision at once (`internal/desk/state.go:324-379`), and line 42 of the same README says "no one has to review them".
- `projects/multicloud-guardrail-adoption/README.md:45` | FALSE | "Each log entry carries a hash of the one before it." | An entry holds only a time, a text and its own hash (`server/server.go:36-40`). The previous hash is mixed into that hash (`server/server.go:129-136`) but is not stored in the entry. The next sentence, that a changed entry no longer fits the chain, is right. True wording: "Each log entry's hash is computed from the one before it." This is the mildest of the four.

VAGUE

- `projects/airgap-gitops-promotion-desk/README.md:84` | VAGUE | "treats a plain IP address as outside" | True for IPv4. A host without a dot counts as inside, so an IPv6 address does too (`package.go:92-95`).
- `projects/lookalike-takedown-pipeline/README.md:40` | VAGUE | "A dead source gets one cheap call per cycle." | Only after two failed cycles; before that it gets three calls per cycle. The one call costs the normal price, up to 40 cents (`feeds.go:22-27`, `pipeline.go:147,203`).
- `projects/platform-decision-record-desk/README.md:43` | VAGUE | "An option with a queue gets a test for repeated messages" | Only options whose messaging is SQS get it (`score.go:169`). The Kafka options do not (`data.go:77,93`).
- `projects/pos-sync-proof-desk/README.md:21` | VAGUE | "On the **Brass Rail Group** card press **Sync**." | Visitors share the state. My fresh session opened on another visitor's run, with one integration already "proven", so step 4 could not show both changing. Step 1 should start with **Reset**.
- `projects/pos-sync-proof-desk/README.md:90` | VAGUE | "The sales are dated December 2026." | The rows planted as faults are dated 2031-03-01, as the live page shows (`internal/posdesk/gen.go:95,133`).
- `projects/wallet-ops-agent-desk/README.md:73` | VAGUE | "off by default" | True for the code, but the live demo has the model on. Runs whose reply it wrote took 28 and 33 seconds, with only "Working…" on the button. Try it should mention the wait.
- `projects/multicloud-guardrail-adoption/README.md:22` | VAGUE | "At the start, 14 of 32 checks pass." | Visitors share the state, so an earlier visit can change the number. Name **Reset sample data** in the step.
- `projects/live-game-stream-desk/README.md:35` | VAGUE | "Cuts a clip from 8 seconds before the tap to 2 seconds after it" | The clip is made of whole 2 second blocks (`internal/stream/playlist.go:61`). The one I played lasts 12.4 seconds, not 10.
- `projects/live-game-stream-desk/README.md:44` | VAGUE | "The advice comes from what arrived at the server." | One of the messages, "Nothing to do yet.", depends on the signal button that was pressed, not on an arrived block (`main.go:151,159-160`).

First three lines: a non-engineer can follow all ten. The hardest words are "runbook" in wallet-ops-agent-desk and "four live criteria" in pos-sync-proof-desk.

## What was run

- `go test ./...` passes in all ten, on Go 1.27.5, not 1.22.
- Both `eval` commands pass (wallet-ops-agent-desk, airgap-gpu-storage-desk).
- All ten servers build, start and answer 200 on their first page.
- live-game-stream-desk: the video script, `npm ci`, `npm test` and `npm run build` all work. The video took 37 seconds here.
- Not run: the `git clone` line (I used an export of the branch) and the `probe` command of chain-node-upgrade-gate, which needs two nodes.
- wallet-ops-agent-desk: after one reset, the five Try it steps ran in parallel sessions, not one after another.
- I pressed the reset buttons on the shared demos and left them reset. Two test decision records remain on platform-decision-record-desk, one proposed and one accepted.

The branch also holds nine older commits that touch eight other project folders. The three README commits touch only `README.md` and `docs/claims.md` in these ten.

## What the check should have caught

- **airgap-gpu-storage-desk:10**: flag "reviewed" or "approved" when the same README says no one reviews.
- **pos-sync-proof-desk:31 and audience-sync-desk:35**: treat a count with a plural ("Three groups with") and "X by X" as absolute words that need a line in `docs/claims.md`. Neither line has one.
- **multicloud-guardrail-adoption:45**: it has a claims line, and that line's evidence is only "Read the hashing". Flag bold claims whose evidence is reading alone.
- Shared state: when a README says "shared by visitors", require the reset button's name in Try it step 1.

Minutes spent: 12.
