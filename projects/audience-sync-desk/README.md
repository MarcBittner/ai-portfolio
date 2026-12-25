# Audience Sync Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://audience-sync-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)

Marketing teams copy lists of customers to ad platforms so the right people see an ad. When the copy goes wrong,
some people are uploaded twice, some are left out, and some who opted out still see ads. This app runs the same
copy job twice, as first written by a coding agent and as fixed in review, and shows who each one gets wrong.

**Live demo: [audience-sync-desk-demo.tanglement.dev](https://audience-sync-desk-demo.tanglement.dev)**

The 12,000 customers and the ad platforms are invented. No data leaves the app.

![The first draft of the sync worker failing all four checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audience-sync-desk/docs/main.webp)

## Try it

1. Open the page. It has already run `First draft by a coding agent` with all four faults ticked. Four checks say FAIL, and the ad platform holds 1,765 people where 1,278 belong.
2. Press **Repair drift**. The list is corrected: 69 people added, 556 removed. Idempotency still fails, because an upload that was already counted twice cannot be taken back.
3. Set **Sync worker** to `After review` and press **Run sync**. All four checks pass.
4. Untick **Audience rule is edited** and press **Run sync** again. Now the reviewed worker fails too: three people are missing. **Repair drift** adds them.
5. Scroll to **The code under review** and open `First draft: draft.go` and `After review: reviewed.go` to compare the two.

## What it does

| Part | What it does |
|---|---|
| Audience and channel | Pick one of three audiences and one of three channels, each needing its own kind of customer ID |
| Who was eligible | Shows how many people are left after each rule, consent included |
| Faults | A reply that times out, a worker crash, people opting out mid-sync, and a rule edited mid-sync |
| Checks | Counts people uploaded twice, missing, opted out but still targeted, or left over from an old rule |
| What happened | A log of the run, batch by batch |
| Repair drift | Compares the channel with the correct list, then adds and removes the difference |

## Why it is built this way

- **A retry does not count people twice.** Each batch carries a key made from the rule version and the batch number, and the channel ignores a key it has seen. The first draft sends no key, so 100 people are counted twice on a timeout alone. Limit: this relies on the ad platform supporting such keys. The simulated one does.
- **Progress is saved after the channel confirms.** The first draft saves it before the send, so a crash skips a batch of 100 people. Limit: the reviewed worker still has a gap. After a crash it builds the list again, without the people who opted out, but continues from the old batch number. The batches have shifted, so three people fall between them.
- **An opt-out is also a removal.** The reviewed worker checks opt-outs just before each send and removes people already uploaded after each batch. Limit: someone who opts out stays in the channel until that batch ends.
- **An edited rule restarts the sync.** The reviewed worker sees the new version, starts again and drops batches from the old one. At the end it removes people the new rule leaves out. Limit: its record of who was sent lives in memory, so a real restart would lose it.

The project's own test checks the reviewed worker with all four faults on. The gap above needs a crash and opt-outs without a rule edit, so the test does not see it.

![The reviewed worker with three people missing after a crash and an opt-out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audience-sync-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|choices and faults| W[Go server]
  W --> E[Audience rules]
  D[Invented customers] --> E
  E --> F[First draft worker]
  E --> R[Reviewed worker]
  F --> C[Simulated ad channel]
  R --> C
  C --> K[Four checks]
  K -->|results and log| B
  K --> P[Repair drift]
  P --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | HTML and plain JavaScript, embedded in the binary |
| Data | Customers made in code from a fixed seed, held in memory |
| Tests | Go `testing` and `httptest` |

## Run it

Needs Go 1.22 or later. No key is needed.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/audience-sync-desk
go test ./...
PORT=8080 go run .   # then open http://localhost:8080
```

## Technical details

- **Shape:** one request to `POST /api/runs` runs the whole sync and returns the result. The server keeps no state between requests.
- **Files:** `draft.go` and `reviewed.go` hold the two workers, `run.go` the faults and checks, `channel.go` the simulated channel. The page shows the source of the two workers from the same files.
- **Faults:** they strike at fixed batches, so a run can be repeated exactly. The crash comes before a send. A crash between the send and the save is not simulated.
- **Limits:** batches of 100 people, and request bodies up to 4096 bytes.
- **Tests:** both workers under all four faults for each audience and channel, each fault alone, the repair, and the web routes.
- **Not included:** a real ad platform, hashing of emails, a queue, a database and sign-in.
