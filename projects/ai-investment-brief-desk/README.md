# AI investment brief desk

Narrow a list of AI ideas to one or two, test the business case and write the board brief. Made-up company, made-up figures.

## What you can do

- Weigh value, feasibility, risk and data readiness, and see the ranking change.
- Change any idea's numbers or add your own.
- Read 36-month cost of ownership, ROI, payback, NPV, sensitivity and break-even adoption for the funded ideas.
- Read the adoption roadmap with its scale-or-stop point, and copy the brief.

## How it counts

- Benefit: hours × 12 × rate × automated share, or new revenue × margin, times adoption, ramping over 6 months after the build.
- An idea with data readiness under 3 of 5, or a negative NPV, is not funded.
- Sensitivity moves one input 30% down and up; adoption stops at 100%.
- Stateless: nothing is stored and no model is called.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
uvicorn invest.api:app --app-dir src --port 8080
```
