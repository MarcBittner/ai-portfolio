# db2-mainframe-form-retirement

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://db2-mainframe-form-retirement-demo.tanglement.dev

![cutover readiness screen](docs/screenshot.png)

An agency is moving its payment voucher system off a DB2 mainframe onto SQL Server and ASP.NET. Before anyone switches the old system off, someone has to show that the data arrived intact, the queries still work and the new screen writes what the old one wrote. This demo puts those three checks on one page. All the data is invented.

## Try it

1. Press **Reset sample data**. The top banner reads **Not yet** and card **1. Migrated data** reads **Blocked**.
2. Open **Data check**. You see 8 differences, such as a credit loaded as a charge and a row that never arrived. Press **Reload with corrected mapping** and they drop to none.
3. Open **DB2 queries** and press **Convert to T-SQL**. `FETCH FIRST 20 ROWS ONLY` becomes `TOP (20)`, and `WITH UR` is listed under **Needs a developer**.
4. Open **Voucher form** and press **Save voucher**. The new voucher appears with the fixed-width record for the batch job. Press **Approve** while **Approve as** shows the clerk: it is refused.
5. Change **Approve as** to **D. Okafor (supervisor)** and press **Approve**. Then open **Audit trail** to see the save, the refusal and the approval.

## Why it is built this way

- **Compare field by field, not just totals.** A lost leading zero or a garbled name leaves every total unchanged.
- **The converter says what it could not do.** Isolation hints and access path hints need a person's decision, so they are listed instead of guessed.
- **The new form writes the old record.** The batch job downstream does not have to change on the same day as the screen. Captured entries are replayed and compared character for character.
- **Whoever enters a voucher cannot approve it,** and tax IDs are masked on screen and in the audit trail.

## Technical details

- C# and ASP.NET Core 8 MVC with Razor views and antiforgery tokens. The SQL copy is an in-memory SQLite database, so the demo runs in one small container. The converter produces T-SQL and SQL Server connection strings as text; the demo does not run them against SQL Server.
- There is no DB2 server. The DB2 side is a fixed-width unload with a trailing sign character on the amount, built from sample rows.
- `Domain/Record.cs` reads and writes the record, `Domain/Db2Converter.cs` rewrites SQL, `Domain/Desk.cs` holds the load, comparison, entry rules and audit trail.
- The converter covers the constructs in the sample programs and a few common ones. It is not a SQL parser.
- Sign-in is a name picker, not real authentication. State is shared by all visitors and is lost on restart.
- Tests cover the record format, the faulty and corrected loads, the converter, the connection string, the replayed entries, the approval rules and the pages.

Run it:

```sh
docker build -t cutover . && docker run --rm -p 8080:8080 cutover
```
