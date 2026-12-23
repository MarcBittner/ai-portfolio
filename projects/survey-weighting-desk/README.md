# survey-weighting-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://survey-weighting-desk-demo.tanglement.dev

![survey weighting screen](docs/screenshot.png)

An agency surveys residents about a benefit program, but some kinds of people answer more often than others, so the raw totals mislead. This desk weights the answers to match the population, shows what changed, and lists where outreach should go next. All data is invented.

## Try it

1. Tick **Age**, **Gender**, **Region** and **Education**, set **Weight cap** to 5 and press **Run weighting**. Awareness reads 50.9% against a raw 58.5%.
2. Set **Weight cap** to 1.3 and press **Run weighting** again. A warning says one group is still 12.3 points off the population.
3. Under **Where to reach out next**, change **Question** to *Would you enroll if you qualified?* The list reorders. Open **SQL behind this table** to read the query.
4. Under **Project file**, press **Open** on the earlier run with cap 5. The numbers from step 1 come back.
5. Press **Download method note** for a written record of that run.

## Why it is built this way

- Weights are raked one trait at a time, because a survey this size has too few people in many age, region and education combinations to weight them directly.
- Every weight stays between 1/cap and cap. A few people never speak for thousands, and the screen says when that limit leaves the sample short of the population.
- Each result carries a margin based on the effective sample, which is smaller than the number of responses once weights differ.
- The method note is generated from the saved run, so the written record cannot fall behind the numbers.

## Technical details

- Python 3.11 and Flask REST API, SQLite with parameterised SQL, raking written in plain Python.
- React 18 and TypeScript built with Vite; charts are SVG with D3 scales.
- Population shares for region and age are multiplied to estimate each group's size in the outreach list, which assumes the two are independent.
- Visitors share the saved runs; only the newest 50 are kept, and they are lost when the container is replaced.
- Tests: pytest for the weighting and the API, Vitest for the screen's formatting.
- Not included: sign-in, file upload, survey design weights.

```sh
docker build -t survey-weighting-desk . && docker run -p 8080:8080 survey-weighting-desk
```
