# Did the program prevent early births?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://early-birth-claim-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![statsmodels](https://img.shields.io/badge/statsmodels-4051B5)](https://www.statsmodels.org/)

Someone is about to tell three health plans that a pregnancy support program means fewer babies born
too soon. A mother who joins in week 34 cannot have given birth in week 30, so a careless comparison
makes the program look good by the calendar alone. This app compares week by week and says which
report may be sent.

**Live demo: [early-birth-claim-check-demo.tanglement.dev](https://early-birth-claim-check-demo.tanglement.dev)**

The program, health plans, mothers, births and costs are all made up.

![Three plans with their verdicts and the sentence that may be sent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/early-birth-claim-check/docs/screenshot.png)

## Try it

1. Press **Check the three reports**. Plan A reads **Send it**, plan B **Hold it, the result is gone**, plan C **Too early to say**.
2. Under plan B, read **Three mothers of plan B**. The mother last quarter compared with gave birth before the member had joined.
3. Choose **After her third talk**. The page says 2,828 mothers fewer count as members, and plan C changes to **Hold it, the groups are not alike**.
4. Under **How often is this check wrong?**, open **See the counts**.

## What it does

| Part | What it does |
|---|---|
| Three reports | A verdict, members compared, early births (before week 37) on both sides, the difference and cost per birth with ranges, and one sentence for the plan |
| Held report | What last quarter said, why it does not hold, who looks next and by which day |
| Member definition | Sign-up, first talk or third talk, one choice for all three plans |
| Counted apart | Pregnancies ending before week 20, mothers who left the plan, members with no partner, and how alike the groups are |
| Count | Verdicts on 400 invented years where the truth is known |

## Why it is built this way

- **Same plan, same week.** For weeks 8 to 36, each new member is set beside a mother still pregnant on that day and not yet a member. She may join later. This shrinks the apparent effect a little.
- **Similar mothers, checked.** Twins and an earlier early birth must match exactly. Then the nearest chance of joining, from a logistic regression on what was known before that week, within 0.2 standard deviations on the logit scale. If any feature still differs by more than 0.1, the report is held.
- **Ranges by mother.** One mother can stand in several weeks. The range for early births is grouped by mother. The cost range resamples whole mothers and cuts no large bill.
- **Tested against a known truth.** Counting members from the first talk, in 200 years where the program does nothing, the check sent a gain that was not there 2 times. Last quarter's way, with the same features and matching but no week, did so 195 times. In 200 years where it helps, it found the gain 195 times. The range held the true figure in 382 of 400.
- **Definitions live in SQL.** Three dbt models say which birth belongs to which pregnancy, who is a member from which day, and what a birth cost. dbt unit tests hold the traps, such as a talk typed in late.

![Plan B, held, with three mothers on a line of weeks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/early-birth-claim-check/docs/detail.png)

## Who runs it this way

- [An Epidemiology study, 2023](https://pubmed.ncbi.nlm.nih.gov/36805380/): 111,403 mothers, antibiotics between weeks 24 and 37. Compared week by week, the risk of early birth was 1.11 times as high (1.06 to 1.15). Counting time already passed, it came out as 0.90 (0.86 to 0.94), so the drug looked protective.
- [A design guide for pregnancy studies on healthcare databases](https://pubmed.ncbi.nlm.nih.gov/36722806/): start follow-up at the week of the intervention.
- [The Book of OHDSI, chapter 12](https://ohdsi.github.io/TheBookOfOhdsi/PopulationLevelEstimation.html): the 0.2 caliper and balance checks.
- [MatchIt on balance](https://kosukeimai.github.io/MatchIt/articles/assessing-balance.html): the 0.1 limit. Its stricter 0.05 for key features is not applied here.
- [A care program tested by lottery](https://www.povertyactionlab.org/print/pdf/node/1945): no effect on return to hospital, where comparisons without a lottery can mislead.
- [dbt unit tests](https://docs.getdbt.com/docs/build/unit-tests): tests on SQL with small fixed inputs.

## Architecture

```mermaid
flowchart LR
  G[generator.py: made-up plans] --> S[dbt models on DuckDB]
  S --> C[compare.py: week by week]
  C --> R[build.py: results.json]
  Y[years.py: 400 years] --> J[years.json] --> R
  R --> A[FastAPI] --> P[One page]
```

## Stack

| Layer | Choice |
|---|---|
| Tables | SQL in dbt on DuckDB |
| Comparison | Python 3.11, scikit-learn, statsmodels |
| Server and page | FastAPI, Uvicorn, plain HTML and JavaScript |
| Tests | pytest, dbt unit tests, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/early-birth-claim-check
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m birthcheck.build
python -m birthcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, and nothing a visitor sends is kept. The only input is one of three definitions.
- **Limits:** mothers who choose to join may differ in ways nobody wrote down. A comparison cannot rule that out; a lottery for places could.
- **Limit of the counts:** the invented world joins mothers only on recorded features. Real life need not. All 400 years have plan A's size.
- **Data:** made by `generator.py` from a fixed start. The true effects were committed before any check ran. `python -m birthcheck.years` redoes the counts.
- **Tests:** traps, every pair, ten of the 400 years, and the requests.
- **Assumptions:** the program acts from the first talk; its fee is a made-up $1,300 a member.
- **Left out:** a gap between racial groups. A real program would look at it; this page does not, and race is not used in matching. No forecasts or scores.
- **Main choice:** results are worked out when the image is built. Computing on each click was not taken.
- **At ten times the size:** the pairing loop and the build slow down first; the page does not. The tables are ordinary SQL.
- **People's data:** none is held. Real claims and pregnancy records are sensitive health data with legal duties this demo does not meet.
