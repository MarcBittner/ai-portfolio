# noc-backup-ticket-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://noc-backup-ticket-desk-demo.tanglement.dev

![ticket queue and one open ticket](docs/screenshot.png)

A managed service provider's operations engineer starts the shift with last night's backup results for several customers. Some jobs failed, and some customers can now lose more work than they agreed to. This desk ranks those jobs as tickets, lists the first checks, says when to bring in a senior engineer, and writes the update to the customer. All customers, systems and results are invented.

## Try it

1. Press **Reset sample data**. The queue shows six tickets, three of them **P1**.
2. Click **Harbor Dental Group: HDG-SQL01 patient database**, then press **Close ticket**. It refuses and lists what is still needed.
3. Tick the first box under **First checks**, type what you found in **What you did and found**, and press **Escalate**. The state becomes *escalated* and the history records who has it and what was checked.
4. Press **Record update as sent**, tick the other two boxes, type a closing note and press **Close ticket**. The state becomes *resolved*.
5. Press **Shift handover** for the open tickets, their next customer update and the last note on each.

## Why it is built this way

- Priority comes from how old the newest good copy is against the agreed recovery point objective (RPO), plus repeat failures and a nearly full repository. A failed job inside its RPO is less urgent than an old good copy.
- The server refuses to close a ticket until the checks, the note, the escalation and the customer update are there, so the rule does not depend on memory at 3 a.m.
- Ticket text and change steps (implement, validate, communicate, rollback) are fixed templates, not a language model. An engineer can predict every word a customer will read.
- A successful job can still open a ticket, when the repository is nearly full or no restore has been tested in 90 days.

## Technical details

- Python 3.11 and FastAPI, with one HTML page and plain JavaScript. API docs at `/docs`.
- `rules.py` holds priority, escalation, checks, change plans and the update text. `desk.py` holds the ticket states. `data.py` holds the sample jobs.
- State is in memory, one queue per browser session. It resets when the app restarts.
- Tests: pytest covers queue order, the RPO boundary, the close and escalate rules, the update text and session separation.
- Not included: any connection to backup, monitoring, directory or mail products, sign-in, and sending messages.

```sh
docker build -t noc-backup-ticket-desk . && docker run -p 8080:8080 noc-backup-ticket-desk
```
