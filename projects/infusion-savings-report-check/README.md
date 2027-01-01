# Infusion savings report check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://infusion-savings-report-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

Did an employer save money when workers moved their drip medicines out of hospital departments? A bill that has not arrived yet looks exactly like a saving. This app counts a saving only
for an infusion that really took place, and takes back in the open what was said too early.

**Live demo: [infusion-savings-report-check-demo.tanglement.dev](https://infusion-savings-report-check-demo.tanglement.dev)**

The employer, members, medicines, prices and bills are all invented.

![The savings sentence and the three groups of infusions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infusion-savings-report-check/docs/screenshot.png)

## Try it

1. Press **Check the savings report**. With 3 months of waiting you read one sentence: the saving for July to September, its likely range, and how it differs from the report of 12 October.
2. Open **Saved**, then any infusion. You see units, the member's own hospital price, the price change and what was paid.
3. Read **Lines taken back or changed**: hospital bills that arrived late, one after a bad reaction, and center bills sent again with more units.
4. Set **How long do we wait for bills before a month is called final?** to **No wait**. The sentence turns into an early estimate, many more infusions are open, and the count below moves.
5. Press **Reset sample data** to return to the first screen.

## What it does

| Part | What it does |
|---|---|
| The sentence | Saving, likely range, difference to October |
| Three groups | Saved, Still open, Not a saving. Together they are every due infusion, to the cent |
| What changed | The difference to October, split by cause, with the lines behind it |
| Sentence for the employer | The text that may go out, and who checks the open infusions by which day |
| How far to trust this waiting time | A test over 150 invented employers for each waiting time |

## Why it is built this way

- **The infusion is the unit.** One row is built for each infusion that was due from the member's own rhythm, and bills are matched to it. A month's total cannot tell a missing bill from money saved.
- **Every bill keeps two dates.** The day of the infusion and the day the plan learned of it. "What we said in October" is calculated from what was known on 12 October, not typed in.
- **Missed is never saved.** A known missed infusion counts as zero, and so does one with no bill anywhere.
- **The comparison is the member's own price.** The same units at that member's hospital price before the move, changed by what members who stayed saw. With fewer than 3 of them, no change is taken and the range is widened.
- **The bill that is not here has a number.** Delays are learned from bills by age, allowing for slow bills of recent infusions that cannot be seen yet. The range draws whole members again, because a few members can carry much of the money.

![What was said in October and is now taken back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infusion-savings-report-check/docs/detail.png)

## Who runs it this way

The estimate follows a known actuarial pattern. The build machine could not open these pages, so the points below were read in web search excerpts only.

- [Actuarial Standard of Practice No. 5, Incurred Health and Disability Claims](https://www.actuarialstandardsboard.org/asops/incurred-health-and-disability-claims/): the lag method groups claims by when they were incurred and when they were paid. It also covers separate categories of claims, large claims and follow-up studies.
- [Society of Actuaries, Health Watch, January 2023](https://www.soa.org/sections/health/health-newsletter/2023/january/hw-2023-01-lynch/): for one small regional plan with no run-out, the development method had a mean absolute error of 20.5 percent.
- [CMS place of service codes](https://www.cms.gov/medicare/coding-billing/place-of-service-codes/code-sets): 11 office, 12 home, 19 and 22 hospital outpatient department.

## Architecture

```mermaid
flowchart LR
  W[world.py: invented bills] --> D[(DuckDB)]
  D --> M[dbt models: due, answered, saving]
  M --> R[ranges.py: delays, chance, range]
  R --> P[report.py: report and count]
  P --> J[result.json, made at image build]
  J --> S[server.py] --> B[one HTML page]
```

## Stack

| Layer | Choice |
|---|---|
| Definitions | dbt models on DuckDB, with dbt unit tests for late, reversed, doubled and missing bills |
| Delays and ranges | Python 3.11 and NumPy, fixed seeds |
| Serving | Python standard library HTTP server, one HTML page with plain JavaScript |
| Tests | pytest, ruff |
| Container | Docker, two stages |

## Run it

Needs Python 3.11.

```bash
cd projects/infusion-savings-report-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m infusionsave.build
python -m infusionsave.server
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, nothing typed or uploaded, nothing kept per visitor.
- **Limits:** one employer, one quarter, fixed choices of waiting time. The saving is before the program's fee. Nothing here is medical advice.
- **Data:** 300 invented employers with 4 to 60 members moved, plus the one shown. Ten of the 300 have no real saving. The first 150 are for building, the count uses the second 150.
- **Assumptions:** today is 31 December 2026. A bill answers an infusion within half a rhythm of the due day. Delays and shares are pooled over all employers.
- **Looking ahead:** 6 months of waiting ends on 31 March 2027. The invented data already holds those bills.
- **Range:** it runs from the 5th to the 95th percentile and is stretched to include the stated figure.
- **Left out:** a call list and a demand forecast, each another job.
- **Main choice:** match bills to due infusions. Not taken: compare monthly totals before and after, which counts a late bill as a saving.
- **At ten times the size:** run the dbt models incrementally and learn delays per medicine and place.
- **Real data:** bills are health data. It would stay in the plan's controlled environment. US health privacy law (HIPAA) would apply; its duties were not checked here.
