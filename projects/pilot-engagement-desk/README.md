# Pilot Engagement Desk

A small tool for leading several AI pilots with life-science clients at once. All data is made up.

**Live:** https://pilot-engagement-desk.demo.tanglement.ai

- **Scope a pilot:** nine fixed checks give *Ready to start*, *Start after fixes* or *Do not start yet*, with the fixes, a week-by-week plan and a scope sheet.
- **My engagements:** four invented engagements, worst first, with reasons, one next step, renewal and growth flags.
- **Weekly client note:** drafted from the same numbers.
- **Guided tour:** five steps, from the first check to the note.

The rules are in `src/pilotdesk/engine.py`. No AI model is called and nothing is stored.

## Limits

The thresholds (500 patients as thin, groups under 11 hidden, a 6-week data delay, 4 to 12 weeks) are example values, not a policy of any company.

## Run

```
pip install -e '.[dev]'
pytest -q
uvicorn pilotdesk.api:app --port 8080
```
