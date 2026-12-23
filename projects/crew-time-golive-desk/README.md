# crew-time-golive-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://crew-time-golive-desk-demo.tanglement.dev

![new client setup screen with import problems listed](docs/screenshot.png)

A construction company that moves to a new time tracking product brings a messy employee spreadsheet, and later asks questions the automated help cannot answer. This desk helps the person looking after them: it finds what would break the first payroll, shows why a paycheck came out wrong with the ways to fix it, and turns each fix into a help article. All data is invented.

## Try it

1. On **1. New client setup**, set the **Phase** list to **Cost code** and press **Check import**. Five problems are listed and marked in the spreadsheet.
2. Press each **Change to** button. Then press **Mark done** on the two remaining steps. The label turns to **Ready to go live**.
3. Press **2. Escalated tickets**. On T-1041, read the evidence and press **Turn on daily overtime for this company**.
4. Press **Publish help article** on the same ticket.
5. Press **3. Automated help**, then **Ask automated help**. The question that had to be escalated is now answered. A product feedback item is listed below.

**Reset sample data** starts over.

## Why it is built this way

- Go-live steps stay locked until the employee data is clean, because a test payroll run on bad data proves nothing.
- Each ticket offers more than one fix and says what each costs, so the client can choose.
- Overtime is calculated from clock hours, daily and weekly, and daily overtime hours are not counted twice.
- Automated help matches words in the question against article keywords. It needs no model, and it says when it has no answer.

## Technical details

- Python 3.11, FastAPI, plain HTML and JavaScript. API docs at `/docs`.
- State is held in memory. It resets on restart and visitors share it.
- Tests cover the overtime math, the import checks, the go-live lock and the publish then answer flow.
- Not included: sign-in, multiple clients, file upload, real payroll or accounting connections. Changing the overtime setting records the choice and does not recalculate the export.

```sh
docker build -t crew-time-golive-desk . && docker run -p 8080:8080 crew-time-golive-desk
```
