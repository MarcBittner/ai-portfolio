# Three failures, one old change: who is next?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://slow-fault-who-is-next-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)

Three big customers of a cloud service fail on different days, in different ways. The person who answers for them needs to know if it is one fault, and who fails next. This app checks every shared change, forecasts the others and proposes repairs that wait for a yes.

**Live demo: [slow-fault-who-is-next-demo.tanglement.dev](https://slow-fault-who-is-next-demo.tanglement.dev)**

The cloud, customers, tickets, changes and measurements are all made up.

![The one sentence answer, the climbing lines and the list of who is next](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slow-fault-who-is-next/docs/screenshot.png)

## Try it

1. Press **Look for a shared cause**. You read "One fault, not 3", the update that did it, and a drawing of nine customers' lines climbing to their limit.
2. Set **When may the repair run?** to **Right now**. The repair for the Insurer is refused, because it is in its busy hours. **On Saturday for all** shows three failing first. Then set it back.
3. Press **Approve the first repair: Airline**. In the simulation its line falls, and only then the next repair opens.
4. Press **Copy the note**. It is three sentences to the team that owns the update. **Try a second week with the same page** gives the other answer: three separate faults.

## What it does

| Part | What it does |
|---|---|
| Three checks | Names a change only if every failed customer had it first, the measurements left their course that day, and the same measure stood at its limit each time |
| Twelve measures | All are tested, and the chance figures are corrected for the number of looks (Holm) |
| Forecast | Gives each customer that got the change an earliest and latest time |
| Repair choice | Quiet hours, right now, or Saturday; each shows what it costs |
| Approval | One customer at a time, on a simulated server |
| Same week twice | Lists failures without and with the repairs, each with time to see and time to end |
| Count | 300 made-up weeks, compared with two usual ways |

## Why it is built this way

- **The last change is not the answer.** Each failed customer had its own newer change. The page shows all three and does not name them.
- **Not yet failed is not proof of innocence.** Updates go out in waves, so customers without one are a comparison group. A change that reached everyone has no such group, and the page says so.
- **It can say it does not know.** Two changes in the same waves give "cannot tell", with one cheap trial that would.
- **The server holds the safety rules.** Busy hour, order, one at a time and the yes are checked in `app.py`. A direct call gets HTTP 409.
- **The finder cannot see the simulation.** It takes only tickets, change events and measurements, and a test checks its imports.

Results on 300 weeks no tuning had seen (`count.json`), 75 of each kind:

| Kind of week | This app: wrong / right / no name | Last change: wrong / right | Fisher: wrong / right |
|---|---|---|---|
| One slow shared cause | 0 / 73 / 2 | 1 / 0 | 19 / 7 |
| One cause that hits at once | 0 / 75 / 0 | 0 / 62 | 12 / 7 |
| Three separate causes | 0 / none exists / 75 | 0 / none exists | 19 / none exists |
| Two changes together | 0 / 0 / 75 | 27 / 0 | 19 / 7 |

With two changes together the right answer is "cannot tell"; a usual way that names the acting one is lucky. For a cause that hits at once, the last change is nearly as good. Failures fell inside the forecast span in 94 of 100 cases. Of 100 customers listed, 97 would really have failed within two weeks.

![Repair choices, the refusal and an approved repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slow-fault-who-is-next/docs/detail.png)

## Who runs it this way

- Comparing what got a change with a baseline that did not: Spinnaker canary [judge](https://raw.githubusercontent.com/spinnaker/spinnaker.github.io/master/guides/user/canary/judge/index.md) and [best practices](https://raw.githubusercontent.com/spinnaker/spinnaker.github.io/master/guides/user/canary/best-practices/index.md).
- A Linux server exposes the count of tracked connections and its maximum ([kernel documentation](https://raw.githubusercontent.com/torvalds/linux/master/Documentation/networking/nf_conntrack-sysctl.rst)), and logs "table full, dropping packet" when full ([kernel source](https://raw.githubusercontent.com/torvalds/linux/master/net/netfilter/nf_conntrack_core.c)).
- Changes arrive as [CloudEvents](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md) 1.0, so a real feed could replace the made-up one.
- The usual-way comparison uses SciPy's [fisher_exact](https://raw.githubusercontent.com/scipy/scipy/main/scipy/stats/_stats_py.py).

## Architecture

```mermaid
flowchart LR
  S[sim.py: made-up cloud] -->|tickets, events, measurements| F[finder.py]
  F --> C[forecast.py]
  C --> R[repair.py: busy hour, fall of the line]
  R --> A[app.py: FastAPI] --> P[Page]
  A -->|approved repairs| S
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript, drawings in SVG |
| API | Python 3.11, FastAPI, Uvicorn |
| Maths | NumPy, SciPy (Mann-Whitney, Fisher) |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/slow-fault-who-is-next
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m slowfault
```

Then open http://localhost:8080. `python -m slowfault.count` remakes the count in under a minute on two cores.

## Technical details

- **Privacy:** no sign-in and no typed text. A cookie keeps each visitor's approvals apart, in memory only.
- **Limits:** one kind of fault is shown. The update's fault, the limit raise of 6% and all traffic are made up.
- **Data:** 24 customers, hourly, six weeks.
- **Tests:** the rule, the refusals, a repair that fails, names and order mixed, and one unseen week of each kind.
- **Assumption:** a ticket's opening time is close to the failure; the check looks 12 hours back.
- **Left out:** a live alarm feed, any repair without a person, a real server.
- **Main choice:** statistics and rules decide, no language model. Every step can be read. The option not taken was a model reading the tickets.
- **At ten times the size:** 240 customers fit in memory; the daily figures would move to a time series store and the forecast would run per customer in parallel.
- **Personal data:** none is held. Real host metrics and tickets would need access control, a retention period and a data processing agreement.
