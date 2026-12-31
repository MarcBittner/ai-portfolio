# Two rent figures for one building: which may be reported?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rent-two-systems.demo.tanglement.ai)

A property system's rent roll and the accounting books give different totals for the same building and
month. This app lists the difference lease by lease and allows a figure to be reported only when every
difference is either written into a lease or corrected in the books.

**Live demo: [rent-two-systems.demo.tanglement.ai](https://rent-two-systems.demo.tanglement.ai)**

All leases, tenants and entries are made up.

![The two totals, the answer and the button that corrects one entry](docs/screenshot.png)

## Try it

1. The page opens with a rent roll of $183,250.00, a ledger of $165,251.61 and the answer **Not yet**.
2. Press **Move suite 210's rent to the rent account**. The amount still to correct falls from $13,200.00 to $5,900.00.
3. Press **Cancel the charge to empty suite 510**. The answer turns to **Yes: report $166,651.61**.
4. Press **Start over**.

## How it decides

| Difference | Rule (`app/tie.py`) | Result |
|---|---|---|
| Free month | The lease waives the month and the books hold no rent | Allowed |
| Part month | The lease starts inside the month and the books hold the rent by the day | Allowed |
| Wrong account | The missing rent sits in another account | Must be corrected |
| Billed after the end | The lease ended before the month and the books still charge it | Must be corrected |
| Anything else | No rule covers it | Closed until someone finds the reason |

The notes in dashed boxes are answers from Claude Sonnet recorded once while building
(`assistant/prompt.txt`, `app/notes.json`). They suggest where to look. No number comes from them, and a
test removes them and compares every number.

It compares rent billed for one month. Straight-line leveling, deposits, service charges and bank receipts
are left out.

Why a tie-out like this: [rent roll accounting](https://www.accounstone.com/blog/rent-roll-accounting),
[month-end close checklist](https://rea.co/monthly-close-checklist-property-management-companies/).

## Run it

```
pip install fastapi==0.115.6 uvicorn==0.34.0 pytest httpx
pytest tests
uvicorn app.main:app --port 8080
```
