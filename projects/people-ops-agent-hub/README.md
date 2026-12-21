# people-ops-agent-hub

A small People team cannot hire, onboard and support a fast-growing company by copying data between a hiring platform, an onboarding academy and a time-off tool. This hub shows one connected record with four agents on top of it: CV screening, time off with a coverage plan, onboarding reminders by stage, and a check for outdated or incomplete records. The same data is served through MCP with role permissions, and the screening agent is measured against the decisions hiring managers actually made before a newer model may replace it. Everything is simulated: all people are fictional and no message leaves the page.

**Live:** https://people-ops-agent-hub-demo.tanglement.ai

## Try this (about three minutes)

1. **One event, five platforms.** Pick a hired candidate and press "Send offer accepted". The webhook marks the hire, creates the record, enrols the academy course, books the calendar and invites Slack. Send it again: the duplicate is ignored.
2. **CV screening.** Screen Fabio Costa with `screen-v1` (advanced, ten keywords) then `screen-v2` (not advanced, flagged: no measurable outcome stated, validate the profile). Tick "ask the model too" to see a model score next to the rules; a model answer with a skill that is not on the CV is rejected.
3. **Time off.** Pablo Nunez, 12-22 to 12-24: the only other backend engineer is on leave and one is a new hire, so the agent escalates to a person. Maya Reyes or Nico Duarte on other dates are approved with named cover.
4. **Onboarding and records.** Remind the new hire: only the stages that are due go out, once. Then list outdated, incomplete and mismatched records, each with the proposed fix.
5. **MCP by role.** As `leadership`, call `okr_dashboard` (works), then `list_candidates` (refused). As `people_ops` the same call returns salary expectations; as `hiring_manager` it does not.
6. **Measure.** Compare `screen-v1` with `screen-v2` on 12 decided candidates. The upgrade is allowed only if ranking, agreement and false advances do not get worse.

## Why it is built this way

- Rules own the decision (approve, escalate, advance); a model may add a score or wording, and its output is checked as structured data before it is shown.
- One webhook handler with an event id replaces copying between systems and is safe to receive twice.
- Leadership builds OKR dashboards from aggregates; person-level fields stay behind roles, and every refusal is in the audit list.
- An agent is production software: a new model or prompt version runs against real decisions first, and a worse one is blocked.

## Run it locally

```bash
cd projects/people-ops-agent-hub
pip install -e ".[dev]"
PYTHONPATH=src uvicorn peopleops.api:app --port 8080
PYTHONPATH=src python -m peopleops.evaluate   # exits 1 if the upgrade gate points the wrong way
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "ask the model too". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, in-memory state; 128 MB container, `GET /health`, `$PORT`.
- **MCP:** `POST /mcp`, JSON-RPC 2.0 (`initialize`, `tools/list`, `tools/call`); tools `list_candidates`, `list_employees`, `record_issues`, `okr_dashboard`; role from the `x-role` header; refusals return error `-32001`. A real deployment would put OAuth in front of it instead of a header.
- **Agents** (`agents.py`): screening returns score, breakdown and flags; time off checks each day for an experienced teammate who is not on leave and not a new hire; onboarding sends the stages due since the start date; the record check flags updates older than 90 days, no manager, course not started after a week and no rating after six months.
- **Model check** (`validate_model_screen`): reply must be one JSON object, an integer score from 0 to 100, and every skill it lists must be on the CV; otherwise the rules answer and the page says why. The `offline` tier of the gateway counts as no answer.
- **Eval** (`evalm.py`): agreement at a 70 threshold, AUC, false advances and missed hires per version; gate: AUC and agreement not lower, false advances not higher. The 12 candidates and their decisions are authored for this repo, so the eval shows the mechanism, not accuracy on real hiring data.
- **API:** `/health`, `/api/state`, `POST /api/screen`, `/api/time-off`, `/api/onboarding`, `GET /api/records`, `POST /webhooks/offer-accepted`, `POST /mcp`, `GET /api/eval`, `/api/outbox`, `POST /api/reset`.
- **Limits:** no real Slack, Gmail, calendar, ATS or HRIS is called; restart or reset clears state.
