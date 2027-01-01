# Which users does a winning test hurt?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://winning-test-group-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![statsmodels](https://img.shields.io/badge/statsmodels-4051B5)](https://www.statsmodels.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://docs.getdbt.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A new app version can win on average and still lose users in one group. This page checks twelve
groups and says for each: release, stop, or keep testing. It is for whoever has to sign off the release.

**Live demo: [winning-test-group-check-demo.tanglement.dev](https://winning-test-group-check-demo.tanglement.dev)**

The sleep app, its users, the test and all figures are made up.

![Twelve groups of users, each with its change, range and answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/winning-test-group-check/docs/screenshot.png)

## Try it

1. The first card shows **Old** 7.5%, **New** 7.8%, **Change** +4.1%. Press **Check every group**. It reads: release to ten groups, stop for Spanish, keep testing for tablets for 35 more days.
2. Under **Largest loss any group may take**, choose **5 percent**. Only nine groups are released: tablets need 217 more days and the older app version 14.
3. Choose **15 percent**. Eleven groups are released and only Spanish stops.
4. Choose **10 percent** again and press **Copy the answer**. You get four lines of text.
5. Press **Show the SQL and its data tests** to see how app events became counts.

**Take the tour** has four steps. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Answer | One sentence, and a note when one group only looks weak because of another |
| Twelve groups | Phone, language, how they came, app version: change, range of doubt, answer in words |
| Limit | 5, 10 or 15 percent. The plan said 10 |
| Counted errors | How often the rule was wrong on made-up tests with known truth |

## Why it is built this way

- **No proof of harm is not a release.** A group is released only when its range rules out a loss larger than the limit. A small group gets "Cannot tell yet" and a number of days, in whole weeks.
- **Twelve searches need a correction.** In 1,000 made-up tests where nothing changed, at least one group looked harmed in 36% without correction and in 4.8% with the Holm method.
- **Shared users are pulled apart.** Most Spanish speakers here use Android. Each harmed or weak group is looked at without the other, so the one carrying the loss is named.
- **A broken split gets no answer.** If one version has far more users than the other, the group shows no result.
- **The errors are shown.** At the 10 percent limit, in 100 tests, the tool released 0 of 97 hurt groups, stopped 0 of 882 healthy ones and could not tell for 80. "Every group, no correction" released 1 and stopped 0. "Total only" released 5 and held back 187 healthy groups.

What still fools it: a loss just over the limit in a small group. In the other 100 tests it released a tablet group that truly lost 11.4%.

A hurt group can show "Release" when its loss sits only with users another group holds back. People get it only if all four of their groups say release. The page counts these apart.

![The answer, the limit and the counted errors](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/winning-test-group-check/docs/detail.png)

## Who runs it this way

Read through search extracts; the pages did not open directly.

- A [paper on decision rules for tests with guardrail measures](https://arxiv.org/abs/2402.11609), from authors at Spotify: guardrails read as "not much worse" need no correction of the false alarm rate, but do need more power. Applying it to groups is this project's step.
- [Confidence guardrail lessons](https://confidence.spotify.com/bootcamp/advancing-experimentation/guardrail-metrics-and-nims): ship only when every guardrail is shown to be not much worse.
- GrowthBook: [Holm correction with all dimension groups in one family](https://docs.growthbook.io/statistics/multiple-corrections), and a [written decision rule](https://docs.growthbook.io/app/experiment-decisions) that includes "Do No Harm". "Every group, no correction" is close to it.
- [Eppo](https://docs.geteppo.com/statistics/sample-ratio-mismatch/): split check by chi-squared test at 0.001. [Statsig](https://docs.statsig.com/experiments/statistical-methods/methodologies/srm-checks-whn): the split broken down by dimension too.
- dbt [data tests](https://docs.getdbt.com/docs/build/data-tests) and [DuckDB setup](https://docs.getdbt.com/docs/core/connect-data-platform/duckdb-setup).

## Architecture

```mermaid
flowchart LR
  S[synth.py: made-up events] --> D[dbt on DuckDB: one row per user, counts per day]
  D --> J[JSON files, made at build]
  S2[synth.py: 200 tests with truth] --> C[count.py] --> J
  J --> W[server.py]
  W --> K[check.py: statsmodels, scipy]
  W --> P[One web page]
```

## Stack

| Layer | Choice |
|---|---|
| Data path | SQL in dbt Core 1.11 on DuckDB, through dbt-duckdb |
| Statistics | Python 3.11, statsmodels, SciPy, NumPy |
| Server and page | Python's built-in HTTP server, one HTML file |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. The build makes 400,000 made-up users and takes about two minutes.

```bash
cd projects/winning-test-group-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m groupcheck.build
python -m groupcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, and nothing a visitor types is kept.
- **Data:** only counts reach the running app. The first opening counts for repeat users and language changes.
- **Tests:** dbt data tests stop the build on failure. Python tests cover each trap and the limit itself.
- **The 200 tests:** half hurt nobody, the rest hurt one or two groups by 3 to 25 percent. The page shows the last 100.
- **Assumptions:** all users have had their seven days; daily new users stay the same.
- **Limits:** no week by week view. Days give an 80% chance to clear one group, less for all twelve. All made-up tests have a small gain, so false alarms are rare in them.
- **Left out:** questions in plain words, a test planner, a model that picks who sees the price, health claims.
- **Main choice:** release needs proof. Not taken: stop only on significant harm, which costs no extra days but cannot say it does not know.
- **At ten times the size:** the event store does the counting; the check still reads 72 rows.
- **Real data:** none here. With real events, settle where they are held and which privacy law applies.
