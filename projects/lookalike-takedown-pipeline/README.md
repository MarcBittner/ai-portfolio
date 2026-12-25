# Lookalike Takedown Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lookalike-takedown-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)

Fake websites, social accounts and apps pose as a credit union to steal passwords and money. This app
collects candidates from four sources, scores how much each one looks like the real brand, and prepares a
takedown report for a person to approve. It keeps working inside a budget when a source goes down.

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
| Cases | Ranks candidates by risk, with the points behind each score and where it was seen |
| Draft takedown report | Writes the message to the registrar, platform or app store from the evidence |
| Pipeline log | Records outages, recoveries, skipped sources and decisions |
| Bad records kept aside | Lists records that could not be read, with the reason |

## Why it is built this way

- **A checkpoint moves only after the records are stored.** An outage delays work, and the backlog is read once the source returns. Limit: the store is memory, so a restart starts the sample over.
- **A dead source gets one cheap call per cycle.** After two failed cycles the retries stop, because each call costs money. Limit: recovery is noticed at the next cycle, not at once.
- **A tight budget goes to the sources that find the most.** They are ordered by threats found per cent spent, and each gets one page before a second is planned. Limit: if the budget stays below the price of a costly source, that source is not read again until you raise it.
- **Points come from written rules.** An analyst sees the reason for each part of the score. Limit: the rules cover swapped characters, some Cyrillic letters and single typos. A name with one extra letter plus another word, such as "harbourcu-login.com", scores zero.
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
  D --> T[Draft report]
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

Needs Go 1.22 or later. There are no keys and no database.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/lookalike-takedown-pipeline
go test ./...
PORT=8080 go run .   # then open http://localhost:8080
```

## Technical details

- **Privacy:** no personal data is collected. The sample state is shared by whoever has the page open, and **Reset sample data** restores it for them too.
- **Scoring:** a score of 70 or more needs approval, 40 or more needs review, and lower ones are counted as harmless. Points add up and stop at 100.
- **Official names:** the brand's own domain, its subdomains and its account score zero, so they do not become cases.
- **Duplicates:** one domain spelled two ways becomes one case with two sightings. A new name in the same campaign opens a new case.
- **Limits:** the budget must be between $0 and $1000. The log and the list of bad records keep the latest 40 entries.
- **Tests:** merging, official names, an outage compared with a run without one, the budget cap, bad records, closed cases and the API.
- **Not included:** real data sources, sending reports, storage, sign-in and a language model.
