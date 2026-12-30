# Systems stability planner

Business applications and data feeds keep breaking: what gets fixed in 2027, with this budget and these teams?

Live: https://systems-stability-plan.demo.tanglement.ai

- Ranks systems by the person-hours lost to incidents and failed changes.
- Searches every set of work that fits the budget and the teams, then lays it out by quarter with what each piece needs first.
- Shows which hours of the day no support site is on shift.
- Writes a short note for the people who decide.
- All figures are made up. Replace them with your own incident and change records.

Stack: Python 3.11, FastAPI, plain HTML, CSS and JavaScript, Docker.

```
./run.sh setup && ./run.sh test && ./run.sh serve
```
