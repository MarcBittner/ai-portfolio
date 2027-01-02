# New computer cabinet: what must the standard data hall change?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://new-cabinet-standard-hall.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

Whoever owns the design standard for data halls has to know what a hotter, heavier computer cabinet
breaks. This app checks one standard hall against the new cabinet, shows which equipment becomes
too small, what four sites do about it, and writes the change request.

**Live demo: [new-cabinet-standard-hall.demo.tanglement.ai](https://new-cabinet-standard-hall.demo.tanglement.ai)**

Made-up hall, sites and equipment. Not an engineering document: a licensed engineer checks and signs a real one.

![The table of equipment that is too small, with the plan of the hall](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/new-cabinet-standard-hall/docs/screenshot.png)

## Try it

1. Leave **Cabinet B** chosen and press **Check the hall**. You read "48 of these cabinets fit, if 8 of 9 equipment types change."
2. In the **Generator** line, press **1,807 kW each**. The sum shows it fitted at first and fails only after the other changes. Below, **South** is stopped by its poured floor.
3. Choose **Cabinet C** and press **Check the hall**. The same power now needs larger air coolers, not larger water cooling units.
4. Under **Change request**, set **Sign as** to "Electrical design lead (made up), who drew it up" and press **Approve**: refused. Set "You, head of design" and approve. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Cabinet choice | Three data sheets: power, heat into water, water temperature, weight |
| Equipment table | Nine types: need, revision 7, new size and the sum |
| Plan of the hall | Six rows and the plant, too small marked |
| Four sites | Take revision 8, or keep an exception |
| Change request | Approve or send back, printable page, CSV |
| Today's cabinet | A fold showing it changes nothing |

## Why it is built this way

- **One item is always out.** Each of the four power units is removed in turn. A row moves whole to its partner, and the most loaded unit counts, never the average. The other plant keeps one spare.
- **The chain is followed to its end.** Larger water units have larger pumps. Those load the power units, then the generators and transformers. `calc.py` recalculates until nothing changes. Sizes only go up, so it ends.
- **No size is invented.** If a list has no size large enough, the page says so and gives the number of cabinets that fit.
- **A second calculation checks the first.** `second.py` shares only the data with it. Both run on 60 other made-up cabinets, ten of which are worked by hand in `tests/hand_worked.txt`. A disagreement would be shown on the page.
- **The server holds the decision.** The request freezes cabinet, hall figures and result under one SHA-256 fingerprint. The author cannot approve it, and a changed figure is refused.

![Four sites, one of them stopped by its floor, and the change request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/new-cabinet-standard-hall/docs/detail.png)

Everything here is arithmetic that an engineer can check by hand, so no AI takes part.

## Who runs it this way

Public sources, opened January 1, 2027. The hall and its sizes are made up.

- [A shared data hall design](https://www.opencompute.org/wp-content/uploads/2026/12/Open-Data-Center-Specification-V1.0.0-FINAL.pdf), effective November 12, 2026: "Each data hall must provide at least 4 power blocks". Its table 3 gives 547 kW for 3 inch and 972 kW for 4 inch pipe at 1.5 liters a minute for each kW and 3 meters a second, the figures used here.
- [A handbook page on change control](https://www.nasa.gov/reference/6-5-configuration-management/): "A waiver is a documented agreement intentionally releasing a program or project from meeting a requirement" and "Authorized waivers do not constitute a change to a baseline". South's exception works this way.
- [Liquid cooling water classes](https://www.ashrae.org/File%20Library/Technical%20Resources/Bookstore/Emergence-and-Expansion-of-Liquid-Cooling-in-Mainstream-Data-Centers_WP.pdf): the classes W17, W27, W32, W40 and W45 carry their highest water temperature in the name.
- [Protective device sizing](https://iaeimagazine.org/2016/may2016/100-vs-80-choosing-the-right-ocpd-solution/): a device "must be sized at 125% of the continuous load", so the load is at most 80 percent of it.
- [Transformer lead times](https://powermag.com/transformers-in-2026-shortage-scramble-or-self-inflicted-crisis/): power transformers averaged 128 weeks and switchgear 44 in a 2025 survey, so a changed size is a matter of years. The lead times on the page are made up.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[server.py]
  S --> V[view.py: words and sums]
  V --> C[calc.py: exchange until nothing changes]
  V --> T[sites.py: four sites]
  S --> R[change.py: request and approval]
  S --> P[sample.py: 60 cabinets]
  P --> C
  P --> D[second.py: trial of every size]
  C --> H[(hall.py: made-up data)]
  D --> H
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, standard library only |
| Page | One HTML page, plain JavaScript and CSS |
| State | In memory, one copy for each visitor |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11.

```bash
cd projects/new-cabinet-standard-hall
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m hallstd
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in. A random cookie keeps each visitor's requests apart. Nothing is written to disk.
- **Limits and tests:** bodies stop at 4,096 bytes, reasons at 300 characters, 500 visitors are remembered. Tests cover the rules, refusals and server.
- **Data:** the hall, the sites, the lead times, outdoor temperatures and people's roles are all made up.
- **Assumptions:** 415 V three phase, power factor 0.95, current at most 80 percent of rating. Generators run at 90 percent at most. Pipes are sized at 1.5 liters a minute for each kW, 3 meters a second, using the nominal bore. Water without a chiller is the hottest outdoor temperature plus 8 C. Pumps and fans of all installed units draw power.
- **Left out:** prices, a yearly efficiency figure (it needs a year of weather), short-circuit and voltage drop checks, free input fields, drawings, sign-in.
- **Main choice:** sizes come from closed lists and plain sums. The option not taken, an optimiser over all layouts, would be harder to check by hand.
- **At ten times the size:** requests need a database and real sign-in, and halls of several layouts need their rows and feeds as data.
- **People's data and duties:** none is asked for. A typed reason stays in server memory. Real named signers would bring the privacy law of their place with them.
