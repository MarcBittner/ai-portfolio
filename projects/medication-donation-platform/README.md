# Offering spare medicine to other states without the email thread

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://medication-donation-platform-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Health systems have medicine they will not use, and offering it to someone else tends to mean
a long email thread. This app takes each offer as a form and screens each line, using some
rules of the receiving state. Lines that are not rejected wait for a pharmacist.

**Live demo: [medication-donation-platform-demo.tanglement.dev](https://medication-donation-platform-demo.tanglement.dev)**

All health systems, patients and offers are invented. The state rules are made up for the
demo and are not legal advice.

![Donation intake queue with screening results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medication-donation-platform/docs/main.webp)

## Try it

Visitors share one set of data, so start with a reset.

1. Press **Reset demo data**, then **Screen all intake donations**. Each line shows pass, quarantine or reject, with the rules it failed.
2. Press **Reload sample lines**, then **Submit donation**. A fifth donation joins the queue. Press **Screen now** on it.
3. Under recertification, set **Role** to technician and press **Approve** on the first line. You see "Only a pharmacist can recertify a donation line." Set the role back to pharmacist and press **Approve** again. The line shows as approved and 120 units become available.
4. Type Amoxicillin in **Search SKU or drug name** and press **Search**. Then press **Run partner sync**. Two messages are accepted. The shipment log is rejected for a missing temperature, and each card lists the fields it masked.
5. Press **Verify hash chain**. The page reports whether the audit chain is valid.

## What it does

| Part | What it does |
|---|---|
| Donation intake | A queue of offers and a form that submits prepared sample lines |
| Compliance screening | Eight checks per line, with a rule table for 50 states and the District of Columbia |
| Rule explorer | Tries made-up facts against one state's rules |
| Recertification | A pharmacist approves or rejects screened lines that no rule rejected |
| Expiry tracking | Groups active lines by days to expiry and searches a catalogue of 2,000 items |
| Partner messages | Masks identifiers in three built-in sample messages |
| Audit trail | A chain of hashed events |

## Why it is built this way

- **One function judges a line.** Screening and the rule explorer call the same code, and a reject outranks a quarantine. The explorer judges the facts you type, not a stored line.
- **A rule-rejected line cannot be approved.** The server refuses it, whatever role is sent. There is no sign in, so the role is whatever the caller says it is.
- **Unchanged input records no new screening.** The app compares a hash of the donation and its lines. The date is not part of it, so screening again does not notice that a line has since expired.
- **Sample messages are masked before storage.** Values under listed field names, and text in some email, phone and social security formats, become tokens. Other spellings, and a name inside a sentence, are stored as sent.
- **Each audit event carries the previous hash.** A change to a stored event's type or detail fails the check. Its time is not covered, and removing the newest events is not detected.

![Recertification list with approved and locked lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medication-donation-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> V[Django views]
  V --> S[Service]
  S --> R[Screening rules]
  V --> P[Partner messages]
  P --> M[Masking]
  S --> D[(Database)]
  P --> D
  S --> A[Audit chain]
  V --> A
  P --> A
  A --> D
  V --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, Django 5, gunicorn |
| Page | React 18 and TypeScript, bundled with esbuild |
| Data | PostgreSQL when `DATABASE_URL` is a PostgreSQL address, otherwise a database file |
| Tests | pytest, and the Node test runner for the page helpers |

## Run it

Needs Python 3.11 or newer and Node 20 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/medication-donation-platform
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm run build
cd ..
PYTHONPATH=src gunicorn medication_donation.wsgi:application --bind 127.0.0.1:8080
```

Open http://localhost:8080 in a browser.

## Technical details

- **Privacy:** the partner messages are samples in the code. The demo offers no way to send your own.
- **Data:** without a PostgreSQL address the app keeps a database file, by default in the temporary folder. A reset deletes the records and seeds them again.
- **Limits:** a submitted donation takes 1 to 50 lines, each with 1 to 10,000 units.
- **Tests:** among them the state rules, screening, expiry groups, the audit chain, the partner messages and the API.
- **Not included:** sign in, real partner connections or a verified set of state rules.
