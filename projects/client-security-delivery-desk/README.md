# client-security-delivery-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://client-security-delivery-desk-demo.tanglement.dev

![weekly escalations, client colleges and findings](docs/screenshot.png)

One security team looks after several colleges. Each has its own contract, its own open problems and its own people to tell. This desk shows the security lead what to escalate this week, keeps every finding open until a retest proves it fixed, and says whether a new request can be promised. The colleges, staff and findings are invented.

## Try it

1. Press **Reset sample data**. **Escalate this week** lists an overdue incident update and finding RB-101, which is past due with no owner.
2. In the RB-101 row, choose a name under **Choose owner** and press **Assign**. The status becomes *Assigned*.
3. In the RB-102 row, choose **Lena Park** under **Checked by** and press **Close as validated**. It is refused because there is no evidence. Type what the retest showed in **Retest evidence** (at least 15 characters) and press it again. The status becomes *Closed*.
4. Under **New request from a client**, keep **Riverbend College**, **Penetration testing oversight** and **40** hours, then press **Check against contract and capacity**. You see a scope gap and a funding gap, so nothing can be committed.
5. Press **Draft status report**. A report for the college's leadership appears, with a line saying who wrote the summary and what was checked.

## Why it is built this way

- A finding needs written retest evidence from someone other than the fixer, because "fixed" from the person who fixed it is not proof.
- A new request is checked against contract scope, contracted hours and staff time separately, because each gap needs a different conversation.
- An exception needs a named approver and an end date within a year, so accepted risk cannot quietly become permanent.
- Code writes the counts in the report. A language model may add a short explanation, and code checks it: every critical and high finding named, no number that is not in the record, and no claim of its own about what is late or closed. If it fails or no model is available, standard wording is used and the screen says so.

## Technical details

- Python 3.11 and FastAPI with a JSON API (`/docs`), and one static HTML page with plain JavaScript.
- The rules are pure functions in `src/secdesk/rules.py`.
- Data is held in memory. It resets on restart, and visitors share it.
- Tests: pytest covers escalation, closing, exceptions, request gaps, the report check and the API.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the standard wording is used.
- Not included: sign-in, a database, ticketing or scanner integrations.

```sh
docker build -t client-security-delivery-desk . && docker run -p 8080:8080 client-security-delivery-desk
```
