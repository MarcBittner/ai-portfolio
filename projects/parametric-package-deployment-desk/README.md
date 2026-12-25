# Deployment desk for a feeder sizing engine

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engine that sizes power cables is only the start: each customer project still needs its
standards set, its tags cleaned up and a package an engineer can review. This app walks that
job for three invented projects and holds delivery until the checks pass.

There is no live demo at present; **Run it** below starts the app on your machine.

All projects, customers and loads are invented. The copper ratings are simplified, so this is not a
calculation for construction.

![The deployment screen with six stages and three templates compared](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parametric-package-deployment-desk/docs/main.webp)

## Try it

1. The app opens on **1 Deployment**, showing six stages and one project's loads sized under the Hyperscaler, EPC and Developer templates.
2. Open **2 Customer standards** and press **Confirm standards**.
3. Open **3 CAD/BIM sync** and press the button that offers 2 suggested renames. For "Rack Feeder 7", type PB1-RK-A04 in its box and press **Set**.
4. Open **4 Package and delivery** and press **Deliver package rev A**. It is refused, because PB1-RK-B02 is over 400 kW.
5. Press **Split in two** on that row, then **Deliver package rev A** again. A drawing register and a project-management message appear. **Reset demo** starts over.

## Screens

| Screen | What it does |
|---|---|
| Deployment | Shows the stage reached, a comparison of the three templates and a project log |
| Customer standards | The customer's template as editable YAML text, with a confirm button |
| CAD/BIM sync | The exported tags, suggested renames, and boxes for a missing tag or length |
| Package and delivery | Sized feeders, the delivery checks, delivery and a CSV of the schedule |
| Field notes | A list of requirements, bugs and settings, and a box to add one |

## Why it is built this way

- **Customer standards live in a text template.** Voltage, drop limit, derating, tag pattern, sheet prefix and extra rules come from YAML that you can edit on screen. The limit: the three projects and their starting feeder lists are fixed in the code.
- **Delivery waits for five checks.** Standards confirmed, a resolved tag on each feeder, lengths present, feeders sized and no blocking rule hit. Warnings are listed and do not block. The limit: nothing checks for two feeders with the same tag, and tags made by a split are not checked against the pattern until the standards are saved again.
- **A feeder that does not fit is reported with a reason.** If no breaker is large enough, or no conductor fits within the allowed parallel runs, the row is marked unsized. The limit: there is one simplified copper table.
- **Saving new standards withdraws the confirmation.** It also clears a delivered package. The limit: a successful tag or length fix clears the package but keeps the confirmation.

![A delivered package with its drawing register](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parametric-package-deployment-desk/docs/after.webp)

For a feeder with a length, the engine works out the current, then picks the smallest standard
breaker rated at or above that current times the template's continuous load factor. It then tries one run of cable, then two,
and so on, and takes the smallest conductor that carries the load and stays inside the
voltage drop limit. The template says whether the conductor must cover the breaker or the
current times that factor.

A voltage, drop limit, derating or number of parallel runs outside its allowed range is refused
with the reason, and the old template stays.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI routes]
  A --> S[Project state in memory]
  S --> I[Sample design export]
  S --> T[YAML standards]
  S --> E[Sizing engine]
  S --> D[Checks and package]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and uvicorn |
| Templates | YAML read with PyYAML |
| Screen | One HTML page with its script inline |
| State | Python objects in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/parametric-package-deployment-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn pkgdesk.api:app --port 8080
```

Then open port 8080 on your machine.

## Technical details

- **Privacy:** there are no accounts. Visitors share one set of projects and notes, so another person can change what you see. A restart or **Reset demo** clears it.
- **Package:** the register lists four sheet numbers and titles. The feeder schedule is the one file you can download; the other sheets are not generated.
- **Checksum:** delivery records a SHA-256 of the feeder schedule.
- **Project-management message:** it is shown on screen and not sent anywhere.
- **Limits:** a standards file that is otherwise valid but has no tag pattern causes a server error, and can leave that project half updated until you save a complete one or reset. Notes are cut at 400 characters.
- **Not included:** import of real design files, real customer systems and an engineer's sign-off.
