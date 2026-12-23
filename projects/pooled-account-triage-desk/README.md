# pooled-account-triage-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pooled-account-triage-desk-demo.tanglement.dev

![triage desk screen](docs/screenshot.png)

A small team looks after hundreds of business customers and cannot talk to all of them. This desk reads each account's usage, seats, tickets and renewal date, decides who needs a person and who an agent can handle, and fits the people into the hours they have. It also turns what customers say into repeatable plays. The accounts and figures are invented.

## Try it

1. Press **Reset sample data**. **This week** lists the accounts a person takes in 20 hours, and below them the ones that do not fit.
2. Click **Ridge Insurance**. You see its signals, why a person takes it, and a draft note to the customer.
3. Press **Approve draft**. It reads **Marked approved**. Nothing is sent.
4. Drag **Human hours this week** to 40. **A person takes** goes from 9 to 18 and **Waiting for hours** drops from 38 to 29.
5. Open **Voice of customer** and press **Queue this play** on the first theme. The button shows how many accounts were queued.

## Why it is built this way

- Routing is plain rules with a written reason, so a manager can check any call and overrule it with **Give to a person**.
- Human time is the fixed budget. Accounts are ordered by value at stake, urgency and hours needed, and whatever does not fit stays visible.
- The team's wording and the customer's wording are stored separately, so an internal note such as a departed sponsor never lands in a customer's inbox.
- A language model may write the draft, and code checks it: the account is named, no discount or promise, no number that is not on record. Otherwise the standard template is used and the screen says so.

## Technical details

- Python 3.11 or later, FastAPI REST API (`/docs`), plain HTML and JavaScript with no build step.
- `triage.py` holds the signals, routing and weekly plan, `drafts.py` the draft check, `plays.py` the themes.
- State is in memory. It resets on restart and visitors share it.
- Tests: pytest for routing, the hours budget, the draft check, model outage and the API.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sending mail, sign-in, a real CRM or usage feed, measuring whether a play worked. Themes are matched by keyword.

```sh
docker build -t pooled-account-triage-desk . && docker run -p 8080:8080 pooled-account-triage-desk
```
