# plant-report-migration-signoff

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://plant-report-migration-signoff-demo.tanglement.dev

![plant reports with figures that differ from the old warehouse, and a teammate's time-zone fix that was refused](docs/screenshot.png)

A manufacturer moves its plant reports to a new data warehouse, and the new numbers do not match the old ones. Nobody will switch over until they do. This demo shows each figure that differs and the order lines behind it, lets a lead consultant review the team's fixes, and only signs a report off when it matches. All data is invented.

## Try it

1. Press **Reset demo**. It reads **0 of 27 figures match the old reports**. Click the red Toledo, Sep 2026 figure under **Net shipped revenue** to see the order lines that differ and why.
2. Under **Team changes to review**, press **Preview** and then **Merge** on **Convert boxes to pieces**, **Leave out canceled lines**, **Leave out sales to our own companies** and **Measure on-time against the confirmed date**. It reads **5 of 27**.
3. On **Shift ship times back 5 hours**, press **Merge**. It is refused, because order lines that are right today would move to the wrong month.
4. Type a line in **Note to Dan** and press **Send back**. A new change appears, **Use each plant's own time zone**. Press **Preview**, then **Merge**. It reads **27 of 27**.
5. Press **Sign off** on each of the three reports, then **Draft status note** for the message to the client.

## Why it is built this way

- The old warehouse's rules are the target. Each figure is compared by report, plant and month, so a total that happens to agree cannot hide two plants that are both wrong.
- A change is refused if it moves a line that was right into the wrong month, even when the number of matching figures goes up. That is the trap in a fix that was only checked on a few rows.
- Sign-off is enforced by the server, not by a disabled button.
- A language model may reword the status note. Code rejects a draft that drops a report or adds a number, and the fixed template is shown instead. The screen says which one you are reading.

## Technical details

- Python 3.12 and FastAPI with one static page. The old and new load rules are SQL, run on an in-memory SQLite database. SQLite stands in for the warehouse: the demo does not connect to Microsoft Fabric, Power BI, SQL Server or an ERP.
- Time zones are converted with a small SQL function over the standard `zoneinfo` database.
- Tests (pytest): the unfixed load cannot be signed, the fixed-offset shortcut is refused in any order, the good changes merge in any order, the drill-down names each cause, and the note checks.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: real connectors, DAX measures, access control, sign-in. Visitors share one project, reset on restart.

```sh
docker build -t signoff . && docker run -p 8080:8080 signoff
```
