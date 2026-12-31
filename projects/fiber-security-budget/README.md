# Security budget planner: what to fund, what risk stays

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-fund-plan.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security director has a budget and more projects than it pays for. This planner takes a yearly
budget and ten candidate projects of a made-up fiber internet company, returns a three-year plan,
says what was left out and why, and how much loss is still to be expected, as a range.

**Live demo: [security-fund-plan.demo.tanglement.ai](https://security-fund-plan.demo.tanglement.ai)**

All data is made up.

## Try it

1. Press **Fund the projects**.
2. Press **Cut the budget by a fifth**. The management network project falls out, that risk goes up, and it is now marked for the Vice President.
3. Under **You decide the order**, press **Force in** on any project and see which other one falls out.
4. **Start over** brings back the first visit.

## How it works

The risk model uses the [Open FAIR](https://www.opengroup.org/open-fair) factors: threat event
frequency, vulnerability, primary loss, secondary loss event frequency and secondary loss, each a
PERT range. A seeded Monte Carlo simulation in NumPy plays 10,000 years per risk. The same random
draws serve every plan, so differences come only from the choice. The program proposes an order
(most expected loss removed per dollar, prerequisites included); the director can reorder, force in
or leave out any project. A risk above the written yearly limit is marked for the Vice President.

This is not an audit, a certification or a reviewed risk assessment. The ranges, prices, effects and
limit are invented; real use needs estimates from the people who run the network.

## Tests

```
pip install -e '.[test]' && pytest
```
