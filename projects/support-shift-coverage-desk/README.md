# support-shift-coverage-desk

A support team that answers members and providers by phone, chat and email runs on assigned schedules. Everyone has a start and end time, lunch and breaks, phone time every scheduled day (at least 25 hours a week), and a share of holiday coverage. This demo builds that week for an invented team of ten and checks every change against the same rules.

Everything is invented. There is no member, patient or employee data.

**Live demo:** https://support-shift-coverage-desk-demo.tanglement.dev

## Try it (about two minutes)

1. **Today's schedule.** Each row is one person's shift with phone, chat, email, lunch and break blocks. Raise the weekly phone minimum to 30 and see whether the week still holds.
2. **Ask for a later start.** Gus asking for 08:00 is preselected; press **Check the request**. It is approvable only if no time of day gets shorter on phones.
3. **Urgent phone support.** Ask for 2 more people on phones from 14:00 to 16:00. The page moves people off chat and email, says where it cannot, and drafts the notice for a manager to review.
4. **Holidays.** Mark someone on leave for Thanksgiving. The rotation is rebuilt and shows each person's total and any back-to-back holidays.

## Run it locally

```
pip install -e ".[dev]"
uvicorn rota.api:app --port 8080
pytest
```

## Technical details

Python 3.11 and FastAPI, one static page, no database and no model. `src/rota/engine.py` holds all the rules: 15-minute slots, phone blocks placed greedily where the floor is shortest, a start-change check that compares phone shortfall before and after, short-notice cover taken from chat and email, and a holiday rotation ordered by fewest holidays worked with the previous holiday's crew last.
