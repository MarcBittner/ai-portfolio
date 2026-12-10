# Security request intake desk

One front door for what engineering asks of security: design reviews, access requests, vendor reviews, leaks and scanner findings. Each request gets a risk tier, a deadline and an owner at once, and a weekly scorecard shows what is late, even when the person who usually handles it is out.

Live demo: https://security-request-intake-desk.demo.tanglement.ai

All people, teams and requests are made up.

## Try it (about 3 minutes)

1. Press **Leaked production key**. It is tier P1, due in 2 days, and goes to incident response. The page quotes the words that set the tier.
2. Press **Request that tries to set its own priority**. The text asks to be marked low risk; the tier does not move and the page says why.
3. Under **Weekly scorecard**, tick **Priya** as out. Her work moves to the backup. Tick **Sam** as out: vendor review has no backup, so the work lands on the manager and shows as a staffing risk.
4. Press **Move one week forward**. Late counts rise by team. Close a late item and the numbers update.
5. Press **Draft it with the model** for the operating-review note. A draft that cites a request or a figure that is not on the scorecard is blocked.
6. Press **Score tiering and routing** to see the labelled check.

## Why it is built this way

- **A system, not a hero.** Every team has a named owner and a backup. A team without a backup is shown as a risk before it becomes an outage.
- **Code decides, the model gives a second reading.** Tier, deadline, owner and lateness are plain rules anyone can argue with. The model picks a team on its own, and a disagreement goes to a person.
- **Request text is data.** Nothing written in a request can lower its priority.
- **It works with no model.** If the model is busy, the rules' answer stands and the page says so.

## Technical details

- Python 3.11, FastAPI, one static page. No database: the browser holds the scenario state and sends it with each call.
- `engine.py`: risk signals with points, tier cut-offs (P1 2 days, P2 7, P3 14, P4 30), owner/backup/manager fallback, scorecard, and the check on model-written notes.
- Model calls go through the shared LLM gateway (`LLM_GATEWAY_URL`); the tier that answered is shown on the page.
- The labelled check and the rules have one author. It catches regressions; it does not measure accuracy on real requests.
- Run: `pip install -e '.[dev]' && pytest -q`, then `uvicorn secintake.api:app --app-dir src --port 8080`.
