# Commissioning Gate Release

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://commissioning-gate-release-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232a?logo=react)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a data center opens, its cooling and power controls are tested in front of the owner. "98% of
points checked" does not say whether such a test will work. This app reads the check sheets, tells
the engineering lead which BMS and EPMS tests may go ahead, and who should go where to save the rest.

**Live demo: [commissioning-gate-release-demo.tanglement.dev](https://commissioning-gate-release-demo.tanglement.dev)**

All sites, people, costs and readings are invented.

![Four booked tests with the reported percentage, the tests that can run and the advice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commissioning-gate-release/docs/screenshot.png)

## Try it

1. Look at **Test gates**. Flint Creek reports 84% and may **Go**. Cedar Ridge reports 98%, and only 4 of its 10 tests can run. Juniper Flats must **Split the test**, at a cost of $67,600.
2. Press the **Cedar Ridge** row. A gateway was loaded again after the checks, and nothing proves what it changed. That voids 64 checks.
3. Press **Read the compare**, **Load sample compare**, then **Use this compare**. The report shows 5 changed points, and 3 of them were not in the change record. The other checks count again. The manager can go to Juniper Flats, all four dates hold, and the plan falls from $69,400 to $1,800.
4. Open **People** and set **Send to** for Manager to Cedar Ridge. The cost goes back to $69,400. Press **Undo**.
5. Press **Copy decision note** for a text to send to the site leads.

## Screens

| Screen | What it does |
|---|---|
| Test gates | Each booked test with its reported percentage, the tests that can run, and the advice |
| One gate | What the percentage hides, the tests in order, the price of each choice, the work, and the check sheet with **Record a check** |
| People | Who goes where, who is certified for what, and what one more certificate would save |
| Your data | Six tables and the division's standards: edit, paste, open a file or download |

## Why it is built this way

- **A signature is not proof.** The app compares both readings again. It refuses a pass whose readings disagree, a value checked at zero, a check nobody certified signed, and a check on two controllers with one address. It cannot tell whether a reading was really taken.
- **A change voids what it could have touched.** Without a before/after compare, that is every earlier check behind the changed part. The app refuses a compare with a changed tag it cannot trace, or with fewer changed lines than the report counts. It does not check the dates in the report.
- **Points matter only through tests.** An open point in no test does not hold a gate. One open point in an early test holds up every test after it. The app trusts the list of points you give each test.
- **The advice has a price.** Keep the date, split the test or move it: the price counts the idle crew, the return visit, the late days and the notice period. When nobody can finish the work, late days are counted up to 60 working days from today, and the screen says so.
- **People are shared, so sites are planned together.** The app prices every allowed group of people at every gate and takes the cheapest total. A second, slower program gives the same cost on 300 random weeks of two gates and up to five people.

![After the compare: 5 changed points to check again, and the dates hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commissioning-gate-release/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  A[FastAPI] -->|built page| U
  subgraph B[Browser]
    T[Six tables] --> E[Evidence rules]
    E --> P[Planner]
    P --> U[React screens]
    C[Program compare] --> E
    P --> W[Web worker: price of a compare or certificate]
    W --> U
    U <--> L[(Local storage)]
  end
```

## Stack

| Layer | Choice |
|---|---|
| Rules, planner and screens | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```bash
docker build -t commissioning-gate-release .
docker run -p 8080:8080 commissioning-gate-release
```

## Technical details

- **Privacy:** tables and readings stay in the visitor's browser. The server only sends the page.
- **How work is counted:** set-up hours at each controller, minutes for each recheck, and hours for each correction. Change them under **Your data**.
- **What a compare looks like:** plain text that names the changed part. Changed lines start with `+`, `-`, `~` or a word such as Modified, or show old and new values with `->`. A changed internal tag voids every point of its equipment.
- **Simplified:** each person stays at one site until the gates are through. One certified person on site is enough to run a test. Somebody with a certificate does not also count as a trainee. Public holidays count as working days.
- **Limits:** 6 gates, 12 tests for each gate, 10 people, 5 lanes and 4,000 points.
- **Data:** the sample starts on 11 January 2027. **Reset sample data** brings it back, and **Undo** returns to your own.
- **Tests:** evidence rules, costs and dates worked out by hand, the guided path, bad tables, and the slow program.
- **Not included:** sign-in, a plan shared between people, live BACnet or Modbus reading, and drawing files.
