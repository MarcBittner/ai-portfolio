# lot-disposition-reasoner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://lot-disposition-reasoner-demo.tanglement.dev

![lot table with an excursion warning and the proof for a lot with conflicting rules](docs/screenshot.png)

A chip factory has to decide which batches of wafers can ship. The rules have exceptions, two of them can disagree, and some measurements have not been taken yet. This demo decides each batch, shows the proof, and says so when it cannot decide. All data is invented.

## Try it

1. The screen opens on **L-4105**, marked **Conflict**. Its proof shows rule R4 ordering a hold and rule R5 ordering rework.
2. Press **Check the rule book**. It reports that R4 and R5 can contradict and gives an example lot that triggers both.
3. Press **R4 wins: hold**, then **Check the rule book** again. L-4105 reads **Hold** and it reports **No contradiction is possible**.
4. Press **L-4108**. It is on hold and its width measurement (CD) is missing, so the engineering exception cannot apply. Press **Record CD measurement**. It reads **Release**, with the particle rule struck out as defeated by R3.
5. Under **Ask the lot data**, set **Lot class** to **High reliability** and **Decision** to **Hold**, then press **Run query**. You see the SQL and the count per chamber.

**Reset** starts over.

## Why it is built this way

- Rules with exceptions are solved as answer set programs, so an exception defeats a rule only while the exception itself still stands.
- A missing measurement is unknown, not passing. Lists the factory keeps itself, such as chambers in excursion, are taken as complete.
- The same rules are also translated to logic for the Z3 solver, which searches every possible lot for contradictions. A test checks that both give the same result.
- Statistics find the drifting chamber and pass it to the rules as a fact. SQL is compiled from fixed parts and a grade hierarchy, so the same question gives the same query.

## Technical details

- Python 3.11, FastAPI, clingo (answer set programming), z3-solver, SQLite in memory, one plain HTML page.
- `rules.py` holds the policy and writes the clingo program. `check.py` encodes it for Z3. `excursion.py` applies a three-sigma limit to each chamber's five-day mean and ranks chambers by lift. `query.py` compiles SQL.
- The server keeps no state. The page sends the recorded measurements and added priority with each request.
- Tests cover the decisions, exceptions, missing data, the contradiction check, agreement between clingo and Z3 on random lots, and the SQL compiler.
- Not included: an ontology import (the grade hierarchy is written in code), free-text questions, sign-in, rule editing.

```sh
pip install -e . && uvicorn lotreason.api:app --port 8080
```
