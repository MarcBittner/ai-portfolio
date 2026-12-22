# two-program-access-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://two-program-access-desk-demo.tanglement.dev

![access desk screen with leaver accounts, offboarding and access review](docs/screenshot.png)

Two companies merged. Their one IT and compliance person now has two SOC 2 programs, two sets of accounts and people who left but can still sign in. This desk reviews access once, offboards once, and hands each auditor the evidence under their own control numbers. The companies, people and records are invented.

## Try it

1. Press **Reset sample data**. The top shows 6 accounts still on for people who left, 18 accounts not yet reviewed and 6 of 7 controls with exceptions.
2. Press **Offboard Elif Aydin**. Google Workspace is suspended, the help desk seat is removed and the Mac is locked. The vendor portal says it needs a person.
3. In the **Quarterly access review** table, find Elif Aydin's **Vendor portal** row. Type what you did in **Reason** and press **Remove**.
4. In **Controls, both programs**, on **Leavers lose access**, type a plan in **Fix and due date**, press **Raise finding**, then **Verify fix**. It refuses because 3 accounts are still on. Press **Offboard Ben Vale**, then **Verify fix** again. The finding shows **Closed and verified**.
5. Press **Download Tidewater pack**. The file lists each control by its Tidewater number, its result today and the actions you just took.

## Why it is built this way

- One action is stored once and tagged with shared controls. Each program's pack renames them to its own numbers, so nobody collects the same evidence twice.
- Control results are calculated from the live accounts and Macs, not ticked by hand. A finding cannot be closed while its check still fails.
- Offboarding can be run again without harm. Finished steps are skipped and add no duplicate evidence.
- An app with no admin API is never marked done automatically. A person records what they removed.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), plain HTML and JavaScript front end with no build step.
- `core.py` holds the rules (flags, offboarding, control checks, evidence packs), `seed.py` the invented data, `api.py` the routes.
- State is in memory. It resets on restart and visitors share it.
- Tests: pytest covers the offboarding rules, keep and remove rules, finding closure, both evidence packs and the API.
- Not included: real Google Workspace, SaaS or device management connections, sign-in, stored history.

```sh
docker build -t two-program-access-desk . && docker run -p 8080:8080 two-program-access-desk
```
