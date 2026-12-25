# Vigil: One Status Board for a Fleet of Web Apps

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vigil.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Someone who runs many small web apps needs to know which are down, how bad it is and what to
look at first. This app checks them on a timer, keeps recent history, flags weak security
settings and writes a short incident summary.

**Live demo: [vigil.demo.tanglement.ai](https://vigil.demo.tanglement.ai)**

The offline sample run (`./run.sh demo`) uses invented data.

![The public fleet status with up, degraded and down counts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vigil/docs/main.webp)

## Try it

1. Open the live demo. The **Fleet status** view shows each app's state and error rate without an account.
2. Press **Sign in**, then **Need an account?**, enter an email and a password of 8 or more characters and press **Sign up**, then verify your account.
3. Open **Dashboard** and press a row to see its response times and recent probes.
4. Open **Incident AI** and press **Generate summary**.

## What it does

| Part | What it does |
|---|---|
| Status | Public state and error rate for each app |
| Dashboard | Availability, latency, probe history, logs, quality results and pushes |
| Incident AI | A summary of what is down, a severity and next actions |
| Alerts | Rules on down state or thresholds, and the events they raised |
| Security & Compliance | Findings with control mappings, a score and a spreadsheet export |
| Checks | Edit the requests and assertions that define "up" |
| Admin | Add targets and change user roles |
| About | How the app works |

## How the AI is kept honest

- **Code sets the severity.** The level and the order of affected apps are computed from probe results, and the model's own severity is ignored. The limit: if the model returns actions, they replace the built-in ones unchecked.
- **A missing repository scan is labelled in an app's detail.** It reads as not run there. The limit: the score and control list do not count it, so an app can still grade well.
- **A standing breach alerts once.** While a rule stays breached it does not send again. The limit: that memory is lost on restart, and some metric names never fire or stop other alert rules.

![An incident summary with its severity and actions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vigil/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Poller] --> H[App health routes]
  H --> S[(SQLite or MongoDB)]
  S --> M[Rolling summaries]
  M --> A[Alert rules]
  M --> C[Severity in code]
  C --> L[Model or offline text]
  S --> W[Web page by role]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Store | SQLite by default, MongoDB when `MONGODB_URI` is set and its extra package is installed |
| Sign-in | scrypt password hashes, signed cookies, optional Google or GitHub |
| Page | One static HTML file |
| Model | Optional; the page starts on offline text |

## Run it

Needs Python 3.11 or newer. Run from this folder, inside a clone of the repository, because the target list is read from the repository's scripts folder.

```bash
./run.sh setup
VIGIL_DISABLE_POLLER=1 ./run.sh serve   # http://127.0.0.1:8020
./run.sh test
```

Without `VIGIL_DISABLE_POLLER=1`, your copy keeps probing the listed demos in a loop with a 60 second pause.

## Technical details

- **Status.** It comes from probe results and required checks. Degraded means the latest probe passed but recent availability is under 95%.
- **Severity.** sev1 when three or more apps or 30% of reporting apps are down, sev2 for any other outage, sev3 for degradation only.
- **History.** The default database sits in a temporary folder.
- **Ingest.** Logs, quality results and scan results are accepted with a token, or from a loopback address when no token is set. A GitHub webhook needs its signing secret.
- **Channels.** Console works as it is and a webhook needs an address. Email and text messages need credentials.
- **Admin.** The admin account exists only when `VIGIL_ADMIN_PASSWORD` is set. Nobody can sign up as admin. Without `VIGIL_SECRET`, everyone signs in again after a restart.
- **Limits.** The sign-up flow is for a demo and is not fit for real accounts.
- **More.** [docs/DETAILS.md](docs/DETAILS.md) has further detail.
