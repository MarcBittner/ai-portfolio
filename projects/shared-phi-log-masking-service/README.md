# Shared log masking for health insurance identifiers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-phi-log-masking-service-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)

Software teams write logs, and a patient's insurance number typed into a support note can end up
stored there. This is a small shared service that hides such values before a line is saved. It also
shows what a change to the masking rules would expose before anyone ships it.

**Live demo: [shared-phi-log-masking-service-demo.tanglement.dev](https://shared-phi-log-masking-service-demo.tanglement.dev)**

All teams, people and identifiers are invented.

![The page with masked log lines and a blocked rule change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-phi-log-masking-service/docs/main.webp)

## Try it

1. Leave **Product team** on Claims intake and press **Mask lines**. The page reads "Masked: 1 DOB, 3 MBI, 1 SSN". The first two lines get the same token, because they hold one Medicare number written two ways.
2. Press **Review change**. The preselected change stops checking the note field. The answer is **Block: do not ship this**, and the table shows line 3 with the Medicare number and birth date back in clear text.
3. Under **Proposed change** pick **Stop masking dates of birth (easier debugging)** and press **Review change**. The answer is **Needs a written reason**.
4. Pick **Use plain labels instead of tokens** and press **Review change**. The answer is **Safe to ship**.
5. Press **Read the design doc** near the bottom of the page.

## What it does

| Part | What it does |
|---|---|
| Mask a team's log lines | Applies the chosen team's rules to pasted lines and counts what was replaced |
| Review a rule change | Runs old and new rules over the team's sample lines and gives a verdict |
| Adopt it | Shows the lines that add the Python filter, and links the design doc |

## Why it is built this way

- **One set of patterns for every caller.** Teams call one service, so a fix to a pattern reaches them together. It holds only while a team calls it: a log written some other way is not touched.
- **The Python filter withholds on failure.** If the call to the service raises an error or returns the wrong number of lines, the message is swapped for a "withheld" notice. It covers the message, traceback and stack text, not extra fields that a caller attaches to a log record.
- **Tokens let you follow one value.** A token is a keyed hash, cut to eight hex characters. The same number with or without hyphens gets the same token while the key is the same. Without a set `MASK_KEY` the key changes at each start.
- **Losing an identifier rule blocks the review.** Turning off Medicare number or Social Security number detection gives a block verdict, even if no sample line holds one. The verdict is advice and does not itself stop a release.

![A rule change that the review blocks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-phi-log-masking-service/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Python logging filter] --> S[Go service]
  B[Browser page] --> S
  S --> M[Pattern masking by team rules]
  S --> R[Review: old rules against new]
  R --> M
```

## Stack

| Part | Choice |
|---|---|
| Service | Go standard library |
| Client | Python 3.10 or newer, standard library only |
| Page | HTML, JavaScript and CSS, built into the binary |
| Data | Team rules and sample lines written in the code |

## Run it

Needs Go 1.22 or newer, and Python 3.10 or newer for the client.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/shared-phi-log-masking-service
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
go test ./...
go run ./cmd/maskd   # then open http://localhost:8080
```

## Technical details

**What it detects.** Medicare numbers in their standard letter and digit layout, with or without hyphens. Social Security numbers written with hyphens. Dates of birth written as dob, birth_date or date_of_birth, then `=` or `:`, then a date as YYYY-MM-DD or MM/DD/YYYY. Email addresses, if a team asks for them.

**What gets past.** A Medicare number split by spaces, a Social Security number with no hyphens, and a date with no label all pass through. So does a number glued to plain English letters, digits or an underscore. Each team's rules can also name fields to leave alone. Names and street addresses are not looked for.

**Privacy and limits.** The service's own log line carries the team and counts, not the lines it was sent. The service refuses a masking call of more than 200 lines, and reads at most 64 KB of JSON. There is no sign-in, and a proposed rule change is not saved.

**Command line check.** `python -m phimask app.log --url URL --team claims-intake` sends a log file to the service and prints the lines it would mask.

**Tests.** Go tests cover the detectors, the review verdicts, and the masking and review routes. Python tests cover the client, including a failed call.
