# AI and emerging-technology idea desk

Good ideas arrive faster than teams can act on them. This desk takes each one in, scores it on viability, measurability and community impact, checks it against what each business unit has already promised, turns an approved idea into a project with an owner and dates, chases late meeting actions and writes the brief for leadership.

All ideas, people, plans and numbers are made up for this demo.

## Use it
Open the page and press **Take the tour**, or:
1. Move the weight sliders and watch the order change.
2. Press **Review** on an idea, name an owner and a launch date, press **Approve**.
3. Tick off meeting actions, then press **Write the leadership brief**.

## The rules
- Running projects take capacity first, then ideas in score order.
- No measure, or measurability of 2 or less: **Shape first**. Under 55 points: **Park**.
- Approval needs an owner, a measure and a launch date four weeks or more away. Going against the framework needs a written reason, which is printed in the brief.

## Technical details
- Python 3.11, FastAPI, one static page. The rules are in `src/ideadesk/engine.py`; no language model is used.
- The server stores nothing. The portfolio is kept in the visitor's browser.
