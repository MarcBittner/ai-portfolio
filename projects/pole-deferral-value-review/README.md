# Pole Deferral Value Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pole-deferral-value-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

An electric utility planned to replace about a thousand wood poles because they are old. An
engineering model says most can stay, but the old work orders still go out, and nobody can say
which savings are real. This app checks each planned pole against the public strength rule,
follows it to its work order, and shows what may be counted.

**Live demo: [pole-deferral-value-review-demo.tanglement.dev](https://pole-deferral-value-review-demo.tanglement.dev)**

The utility, its poles and its costs are invented.

![The steps from planned poles to booked value](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pole-deferral-value-review/docs/main.webp)

## Try it

1. Press **Start the quarterly review**, then **Open Not matched**. The first order says pole 0734 but lies at pole 0733. Press **Use 0733**. The green line says what moved.
2. Open **Measure first**. The first card is pole 1187: 30.2 inches or more means keep. Type `30.5` and press **Record measurement**. Its $38,600 moves to **Proven to keep**.
3. Open **Proven, but order still open** and press **Mark orders stopped** for River. 145 more orders are stopped. Proven does not change.
4. Open **Value review**, type `9` as **Discount rate** and press **Change the discount rate**. Signed quarters keep their numbers and show a "restated by" line with the reason. **Load the late export** brings 40 stopped orders back.
5. Press **Download the review workbook** and change the rate on its Assumptions sheet. Or open **Use your own files**, press **some rows in centimetres** and **Load these files**. The import stops and offers the fix.

**3-minute tour** walks the same path. Your changes stay in your tab.

## Screens

| Screen | What it does |
|---|---|
| Not matched | Work orders without a pole, each with the reason and a way to fix it by hand |
| Measure first | Poles where a measurement could change the decision, with the value that settles it |
| Proven, but order still open | Work the check says is not needed, by district and planner |
| Value review | Agreed, proven, used and booked, beside the signed quarters |
| Assumptions | The discount rate, the contract, and how far an unmeasured value may be off |
| Use your own files | Three CSV exports, columns matched on screen |

## Why it is built this way

- **Value is split in four: agreed, proven, used, booked.** A pole is used only if it was in the plan, passed on a measured circumference and shell, and its order changed on or after the result date. It shows whether work changed, not why.
- **Doubt is a decision of its own.** Each input that nobody measured gets a range. If the worst case passes, keep. If the best case fails, replace. Otherwise the card names the measurement and the value that decides. A range that is too narrow gives a wrong answer.
- **Deferring is not saving.** The value is cost x (1 - ((1 + cost growth) / (1 + discount rate)) ^ years). The full cost stands beside it: the pole is paid for later. With the discount rate at or below cost growth, the value is zero.
- **An engineering model comes first.** If the export has a safety factor, that factor decides and is shown as "from your model". The built-in check is for poles without one.

No language model is called: a check and a money total must be repeatable.

![A pole with its loads, its strength and the wind at which it falls below the limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pole-deferral-value-review/docs/pole.webp)

## Architecture

```mermaid
flowchart LR
  F[Pole list, plan, work orders] --> I[Import checks]
  I --> M[Matching by number, then position]
  I --> S[Strength check with ranges]
  M --> D[(DuckDB in memory: one ledger view)]
  S --> D
  D --> A[FastAPI] --> B[React page]
  D --> X[Excel workbook with formulas]
```

## Stack

| Part | What it is |
|---|---|
| Server | Python 3.11, FastAPI |
| Joins and totals | DuckDB, in memory |
| Workbook | openpyxl |
| Page | React, TypeScript, Vite, SVG drawings |
| Tests | pytest, Vitest, and the `formulas` package to recalculate the workbook |

## Run it

Needs Docker:

```sh
docker build -t pole-deferral-value-review .
docker run -p 8080:8080 pole-deferral-value-review
```

## Technical details

- **One source for the totals:** the view in `src/polereview/ledger.sql` has one row for each planned pole. The bars, the lists and the workbook rows come from it. The workbook adds them up with its own formulas and stores the results, so a preview shows numbers.
- **Strength rule:** [five hand-worked examples](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/pole-deferral-value-review/docs/WORKED-EXAMPLES.md) with links to the rule. New pole sizes are typical class table values. Check both before real use.
- **Privacy:** the first change copies the sample for your tab. Copies and your own files stay in memory, at most 8 MB and 12,000 rows a file. They go after an hour without use, or earlier when many people are here.
- **Tests:** worst and best case against a grid for 200 random poles, joins against the known truth, two visitors at once, import errors, the workbook against the page.
- **Data:** written by `scripts/make_sample.py`.
- **Not included:** a sealed design calculation, guy wires, soil, the lean of the pole under load, bending at the pole top, sag, trees, sign-in, crew scheduling, and signing a new quarter.
