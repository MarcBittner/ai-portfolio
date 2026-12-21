# Claude Code enablement lab

A kit for running an AI coding-assistant workshop with a customer's engineering team. It finds where the team really is, runs a hands-on lab, and turns the results of each engagement into a method the next team starts from.

**Live:** https://claude-code-enablement-lab-demo.tanglement.ai All data is made up. No model is called: every score is decided by code you can read.

## Try it (about three minutes)

1. **Where is the team?** Press **Example: strong in code, nothing else**, then **Plan the workshop**. The team is placed on a beginner-to-power-user ladder for four surfaces: Claude Code, Claude for Work, Cowork and the developer platform. The agenda starts with the weakest surface. A habit that sits above a missing step is listed as skipped ahead and not counted.
2. **Run the lab.** Load the weak CLAUDE.md and grade it: not usable. Load the strong one: 100. Paste a line such as `API key: sk-...` into the strong one and grade again: the score drops and the secret is called out.
3. **Codify the pattern.** The pattern table shows which deployment patterns have earned a place in the methodology. Add a failed `pr-review-agent` result for a retail bank: its third result moves it to "fix before reuse". Press **Show methodology** for the generated page.

## Why it is built this way

- A workshop goes well when the agenda follows the team's weakest surface, not the presenter's favourite one.
- A shared rules file is the first thing that changes how a team ships, so the lab grades it against seven checks a reviewer can read.
- A pattern is only worth repeating after several engagements. The rule is explicit (3 or more results and 70% success), and failures stay in the record as lessons.

## Technical details

Python 3.11, FastAPI, one static page, no database. The library resets on restart.

- `src/enablab/ladder.py`: the four skill ladders and the unbroken-run scoring.
- `src/enablab/lab.py`: regular-expression checks with weights, secret and length penalties.
- `src/enablab/patterns.py`: engagement records, promotion rule, methodology text.

```sh
pip install -e '.[dev]'
uvicorn enablab.api:app --port 8080
pytest -q
```
