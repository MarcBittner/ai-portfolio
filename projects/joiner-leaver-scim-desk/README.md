# joiner-leaver-scim-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://joiner-leaver-scim-desk-demo.tanglement.dev

![people, access changes and review findings](docs/screenshot.png)

When someone joins, leaves or changes team, a one-person IT function has to change Google Workspace, Slack, Jira and a Mac, and later prove to an auditor that nothing was missed. This desk does that from one HR event and lists whatever does not match. All people and systems are invented.

## Try it

1. Press **Reset sample data**. **Access review** shows 5 open findings, including a person who left but still has Slack.
2. Tick **Jira is down**, then press **Marcus Lee leaves**. Google Workspace, Slack and the Mac finish. The Jira rows read **Not done** and the note for People Ops says so.
3. Untick **Jira is down** and press **Retry what is left**. Only the Jira calls are sent.
4. Press **New hire: Dana Reyes**. Accounts are created with the Engineering groups, and the Mac is enrolled, encrypted, updated and given its software. Press the button again: nothing is sent.
5. Press **Fix** on a finding, then **Download evidence (CSV)**.

## Why it is built this way

- The plan is the difference between the HR record and what each app holds now. A repeated event or a retry therefore does only what is left.
- A failed system does not stop the others. A leaver is cut at Google Workspace first, because it is the sign-in for the rest.
- HR events must carry a valid HMAC signature. **Send a forged event** shows the rejection.
- A language model may word the People Ops note. Code checks that it names the employee and every failed system, otherwise a template is used, and the screen says which.

## Technical details

- Python 3.11, FastAPI and one static page. State is in memory, shared by visitors and reset on restart.
- `POST /webhooks/hris` takes the HR event with an `x-signature` header (HMAC-SHA256 of the body, key `HRIS_WEBHOOK_SECRET`). The sample buttons sign events on the server and use the same code.
- `directory.py` stands in for each app's SCIM 2.0 user API and for the Mac management API. It returns the statuses a real one would: 201, 409, 429, 503. User lists are readable at `/scim/{google|slack|jira}/v2/Users`.
- `sync.py` plans and applies changes, retrying a 429 up to three times. `review.py` maps findings to SOC 2 criteria CC6.1, CC6.2, CC6.3 and CC7.1.
- Tests cover joiner, leaver and role change, duplicate and forged events, outage and retry, rate limiting, review fixes and the note checks.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: real vendor connections, operator sign-in, a database.

```sh
docker build -t joiner-leaver-scim-desk . && docker run -p 8080:8080 joiner-leaver-scim-desk
```
