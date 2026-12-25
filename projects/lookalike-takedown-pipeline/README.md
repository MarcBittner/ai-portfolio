# Lookalike Takedown Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lookalike-takedown-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)

Fake websites, social accounts and apps pose as a credit union to steal passwords and money. This app
collects candidates from four sources, scores how risky each one is, and writes a
takedown report once a person approves. It keeps working inside a budget when a source goes down.

**Live demo: [lookalike-takedown-pipeline-demo.tanglement.dev](https://lookalike-takedown-pipeline-demo.tanglement.dev)**

The credit union, the sources and the threats are invented.

![The sources table with cost per threat, above the scored cases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lookalike-takedown-pipeline/docs/main.webp)

## Try it

1. Press **Reset sample data**. The four sources show as **healthy**, each with the money it has spent and its cost per threat.
2. On the **Certificate logs** row press **Break**, then press **Run collection cycle** twice. The status reads "paused: one probe a cycle", **Waiting** grows to 8, and **Checkpoint** stays at 4.
3. Press **Restore** on the same row, then **Run collection cycle** twice. **Waiting** returns to 0, and the **Pipeline log** says the source is back.
4. Under **Cases**, press **harb0rcu-login.com**. Read why it scored 100, then press **Approve takedown**. A draft report appears. It is not sent anywhere.
5. Type 0.30 into **Budget per cycle $**, press **Set budget**, then **Run collection cycle**. The two costly sources read **skipped: over budget** and their records wait.

## What it does

| Part | What it does |
|---|---|
| Sources | Shows status, backlog, calls, errors, money spent and cost per threat, with a button to test a failure |
| Cases | Lists suspects by state, those waiting for approval first, and by risk within a state. Click one for its points and sightings |
| Draft takedown report | Writes the message to the registrar, platform or app store from the evidence |
| Pipeline log | Records outages, recoveries, skipped sources and decisions |
| Bad records kept aside | Lists records that could not be read, with the reason |

## Why it is built this way

- **A checkpoint moves only after the records are stored.** An outage delays work, and the backlog is read after the source returns, as the budget allows. Limit: the store is memory, so a restart starts the sample over.
- **A dead source gets at most one call a cycle after two failures.** After two failed cycles the retries stop, because each call costs money. Limit: recovery is noticed only at a later cycle that can pay for the call.
- **A tight budget goes first to the sources that find the most per cent spent.** They are ordered by threats found per cent spent, and pages are bought in rounds in that order, passing over a source the money left cannot pay for. Limit: a costly source is not promised a turn. At $0.30 on fresh sample data, two sources stayed unread for 20 cycles.
- **Points come from written rules.** Each part of a score is listed with its points. Limit: the name rules know the brand name, the digits 0 and 1, "rn" read as "m", a few Cyrillic letters and one typo. "harbourcu-login.com" and "www.harbourcu.com" score zero, and a stray 1 can be reported as a look-alike.
- **A person approves each takedown.** The report is a draft, and a dismissed case stays closed when the same target is seen again. Limit: there is no sign-in, so whoever opens the page can approve.

![A case with its score explained and the draft takedown report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lookalike-takedown-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| A[Go server]
  A --> P[Collection cycle]
  P --> M[Budget plan and breaker]
  M --> S[Four sample sources, read at the same time]
  S --> K[Clean the name, merge duplicates]
  K --> R[Score by rules]
  R --> C[Cases in memory]
  C --> D[Person approves or dismisses]
  D -->|approve| T[Draft report]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | HTML and plain JavaScript, embedded in the binary |
| Data | In memory, filled from samples in `feeds.go` |
| Container | A static binary, built with Docker |
| Tests | Go `testing` and `httptest` |

## Run it

Needs Go 1.22 or later. No keys or database.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/lookalike-takedown-pipeline
go test ./...
PORT=8080 go run .   # then open http://localhost:8080
```

## Technical details

- **Privacy:** the data is invented and the page asks for no personal details. The sample state is shared by whoever has the page open, and **Reset sample data** restores it for them too.
- **Scoring:** a score of 70 or more needs approval, 40 or more needs review, and lower ones are counted as harmless. Points add up and stop at 100.
- **Official names:** the brand's own domain, its subdomains and its account score zero, so they do not show in the case list.
- **Duplicates:** the same domain written with other capitals or a final dot becomes one case. A different name is scored on its own.
- **Limits:** budget $0 to $1000. Log and bad records keep 40 entries.
- **Tests:** merging, official names, look-alike letters, an outage compared with a run without one, the budget cap, bad records, closed cases and the API.
- **Not included:** real data sources, sending reports, storage, sign-in and a language model.
