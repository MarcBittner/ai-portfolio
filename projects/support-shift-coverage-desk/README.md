# support-shift-coverage-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://support-shift-coverage-desk-demo.tanglement.dev

![day schedule with phone, chat, email and breaks](docs/screenshot.png)

A support team that answers by phone, chat and email works assigned hours, with a weekly phone minimum and shared holidays. A change that suits one person can leave the phones short. This desk builds the week and checks each change against the same rules. The team and numbers are invented.

## Try it
1. Look at **1. Today's assigned schedule**: each row shows one person's phone, chat, email, lunch and break blocks.
2. Set **Weekly phone minimum** to `20`. Under **2**, pick **Ana** and **10:00** and press **Check the request**. It is refused because phones would be shorter at 12:00.
3. Set the minimum back to `25`. Under **3**, add `5` people from `12:00` to `14:00` and press **Plan the cover**. It says where there are not enough people and drafts the notice.
4. Under **4**, choose **Ana** as on leave for **Thanksgiving** and press **Mark leave and re-rotate**. The holiday rota is rebuilt with each person's total.

## Why it is built this way
- A later start is approved only if no time of day gets worse on phones, which is a rule a person can check.
- Urgent cover is taken from chat and email only, so nobody's breaks or end time move.
- Holidays go to whoever has worked fewest, and the last holiday's crew goes to the back of the queue.
- The notice is a draft. A manager reviews it before anything is sent.

## Technical details
- Python 3.11, FastAPI, one static page, no database and no language model.
- `src/rota/engine.py` holds the rules, in 15-minute slots.
- Tests (pytest) cover the schedule, start changes, short-notice cover, the holiday rota and the API.
- Not included: sign-in, saving changes, a link to a phone or ticket system.

```sh
docker build -t support-shift-coverage-desk . && docker run -p 8080:8080 support-shift-coverage-desk
```
