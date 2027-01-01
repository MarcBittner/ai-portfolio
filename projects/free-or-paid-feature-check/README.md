# Should this feature be free or paid?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://free-or-paid-feature-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

Someone who builds a free tool and wants to earn from it has to decide what stays free. This app
answers that for a real tool's features with one public rule, then shows what breaks if the answer
is reversed.

**Live demo: [free-or-paid-feature-check.demo.tanglement.ai](https://free-or-paid-feature-check.demo.tanglement.ai)**

The five users, the order files and the sign-in system are made up.

![The answer for one feature and what changes when it moves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/free-or-paid-feature-check/docs/screenshot.png)

## Try it

1. Leave **What goes in** on "Find doubled rows" and press **Free or paid?**. You read **Free**, who cares most, and the rule's sentence.
2. Press **Put it on the paid side instead**. You read "Not whole: 1 of 7 findings is gone", and the bookkeeper can no longer work alone.
3. Choose "A history of every past check" and press **Free or paid?**. It is marked **disputed**, with one argument for each side.
4. Choose "A record of who approved what", press **Free or paid?**, then **Put it on the free side instead**. One command is added, and the approval reads "name not verified", because sign-in is still paid.

**Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| The question | Ten features, each placed free or paid by who cares about it most |
| The move | Five made-up users, who is stopped or freed, and what a company would still pay for |
| The real run | Runs a copy of the free tool with that feature's file removed or added, on made-up order files |
| The free tool | `lastgood` compares a new CSV file with the last good one. Download it from the page as a wheel or as source |

The tool in [`tool/`](tool/) is MIT licensed and needs only Python. The paid part in [`paid/`](paid/)
adds sign-in, approvals and a monthly summary.

## Who runs it this way

The rule is the buyer-based open core model. Both pages were opened on 2026-12-31.

- Article: https://opencoreventures.com/blog/a-standard-pricing-model-for-open-core
- Handbook page: https://handbook.opencoreventures.com/startup-manual/open-core/buyer-based-open-core
- Version numbers of the tool: https://semver.org/

The two cases marked as disputed here, team rules and check history, are this demo's own judgment.
The handbook puts audit logs on the paid side, so the history is the closest call: it stays free as a
local list for the person who runs the check, and both stay free because the handbook says not to make a
feature paid when in doubt.

## Why it is built this way

- **A feature is a file.** "Without this feature" means a copy of the package with that file deleted, run as a new process.
- **The free tool never mentions the paid one.** The paid package adds its commands through a Python entry point. A test reads every source file of the free tool for the words.
- **A rename is claimed only with proof.** The new column must hold the same values, in order, in every earlier row. The values must differ among themselves, and no other column may fit. Otherwise both readings are given. Reordered rows therefore count as unproven.
- **Large files are read row by row.** A made-up 200 MB file of 2,918,885 rows needed at most 27 MB of memory and 46 seconds, on a 28-core x86_64 Linux virtual machine. `bench/measure.py` repeats it.
- **Sign-in is a real signature check.** It verifies an RS256 identity token against published keys, then issuer, audience and expiry. Whoever controls the key file controls who counts.

![Who is stopped, and the run without the feature](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/free-or-paid-feature-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[server.py]
  S --> F[features.py: rule and users]
  S --> R[runner.py]
  R -->|copy, delete or add one file| T[tool: lastgood]
  P[paid: lastgood-team] -->|one file| R
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS, JavaScript |
| Server | Python 3.11 standard library |
| Tool | Python standard library, installable with pip |
| Tests | pytest and ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/free-or-paid-feature-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
pip wheel --no-deps -w dist ./tool
python -m freeorpaid
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no cookies, no upload, nothing stored per visitor. The app logs the request line without the caller's address.
- **Limits:** visitors send only the id of one of ten features. Two runs go at once, and others wait up to 30 seconds.
- **Data:** the order files are generated in code for each run and deleted after it.
- **Tests:** one changed cell among a million rows, rename proof and refusal, both wheels in an empty environment, forged tokens, and every move.
- **Assumption:** "management" means whoever answers for other people's work, not for one file.
- **Left out:** prices, sign-up and uploading your own file.
- **Choice:** deleting a file was chosen over an off switch in the tool, which only hides code.
- **Ten times the size:** compute the ten runs once and serve them. A 2 GB file would need about 700 MB of temporary disk.
- **Legal:** the demo holds no personal data of its own. A team that runs the tool keeps approver addresses and quoted cells on its machines, and data protection law such as the GDPR applies to them.
