# driver-shift-annealing-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://driver-shift-annealing-planner-demo.tanglement.dev

![weekly result and annealing roster](docs/screenshot.png)

A delivery depot must cover every driver shift each week without breaking days off, rest or agreed hours. This demo turns those requirements into a binary quadratic model, the form a quantum annealer accepts, and solves it with a sampler. It shows the roster next to a hand-filled one and a proven optimum. All data is invented.

## Try it

1. Open the page and wait a moment. **This week's result for the customer** shows three cards: **Filled by hand** breaks 2 rules, **Annealing** breaks none, and **Exact optimum** gives the yardstick.
2. In **Customer requirements**, tick **Thu off** for **Driver 1** and press **Solve roster**. A new roster appears and Driver 1 is off on Thursday.
3. Set **Penalty strength** to `0.25` and press **Solve roster**. No read is legal any more and the annealing card reports an unfilled shift.
4. Press **Sweep penalty strength**. A table shows how many reads are legal at each of seven strengths.
5. Set **Penalty strength** back to `2` and press **Check fit on annealer hardware graph**. You see how many physical qubits the model needs and the longest chain. Allow up to a minute.

**Download LP file** gives the same rules as a linear program that CPLEX, Gurobi or HiGHS can read.

## Why it is built this way

- One variable per driver and shift that the driver can actually work. Days off are never modelled, so the model is smaller and cannot break that rule.
- Weekly hours are a range, which needs extra slack variables. The page counts them, because they use qubits too.
- Every sample is checked against the rules in plain code, not judged by its energy. A low-energy sample that leaves a shift empty is still wrong for the customer.
- An exact solver runs beside the sampler. At this size it wins, and the page says so. A customer needs to know when a classical solver is enough.

## Technical details

- Python 3.11, FastAPI, one static HTML page.
- Open-source Ocean tools: `dimod` builds the model, `dwave-samplers` runs simulated annealing, `minorminer` and `dwave-graphs` find a minor embedding on a Pegasus P16 graph.
- The exact baseline is HiGHS through `scipy.optimize.milp`.
- Tests (pytest): the default roster is legal; the energy of the optimum equals its preference cost, so the quadratic and linear forms agree; days off are not variables; a weak penalty breaks rules; impossible demand is reported; the LP file lists every variable.
- Not included: quantum hardware or a cloud solver (sampling is on an ordinary CPU), CPLEX or Gurobi runs, sign-in, saved rosters. Limited to 12 drivers and six days.

```sh
pip install -e . && uvicorn shiftplan.app:app --port 8080
```
