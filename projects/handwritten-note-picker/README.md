# handwritten-note-picker

![This week's list of accounts that should get a handwritten letter](docs/screenshot.png)

A sales team can send only so many handwritten notes. This picks the accounts where a note should add the most, writes it, checks it before it is mailed, and measures whether the letters booked more meetings.

**Live:** https://handwritten-note-picker.demo.tanglement.ai · every business, person and number is made up, and nothing is mailed.

## Try this (about three minutes)

1. Look at **this week's list**. Drag "Letters we can send" and the list follows. Open "left out" to see who was skipped and why.
2. Press **Write letter** on any account. A model writes the opening line from the account notes and code assembles the rest. The page says which model wrote it, or that a template did.
3. Press **Approve for mailing**. It passes and is queued.
4. Press **Add a risky line**, then approve again. It is stopped, and each problem is named.
5. Press **Pass** on an account. The next one moves up.
6. Read **Did the letters work?** Two kinds of account gain meetings from letters. Two do not yet, and the page says so.

## Why it is built this way

- **Start with the number to move.** The measure is meetings booked per 100 accounts, against a group held back on purpose. Without that group there is no way to know the letters did anything.
- **Capacity is the real constraint.** Accounts are ranked by yearly value times the extra meetings letters have produced for that kind of account.
- **Code decides, the model words it.** Who may be mailed is a fixed rule. A model line that invents a number, makes an offer or reads like it came from a database is thrown away.
- **People are checked too.** A rep's edit goes through the same checks.
- **Honest about weak evidence.** If the likely range includes zero, it is reported as not proven.

## Run it locally

```bash
cd projects/handwritten-note-picker
docker build -t note-picker . && docker run -p 8080:8080 note-picker
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway to have a model write the notes.

With SQL Server (needs the .NET 8 SDK and Docker):

```bash
docker run -d -p 1433:1433 -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Your-Passw0rd!' mcr.microsoft.com/mssql/server:2022-CU16-ubuntu-22.04
export SQL='Server=localhost,1433;Database=master;User Id=sa;Password=Your-Passw0rd!;TrustServerCertificate=True'
ConnectionStrings__Sql="$SQL" dotnet run --project src/NotePicker.Api
NOTEPICKER_SQL="$SQL" dotnet test tests/NotePicker.Tests
```

## Technical details

**Stack:** C#, ASP.NET Core 8 minimal API, SQL Server, plain HTML and JavaScript.

- The live demo keeps its data in memory, because its host cannot run SQL Server. With `ConnectionStrings__Sql` set, the same app runs on SQL Server.
- [`Db/001_schema.sql`](src/NotePicker.Api/Db/001_schema.sql): tables with check constraints, and a filtered covering index over mailable accounts.
- [`Db/002_procs.sql`](src/NotePicker.Api/Db/002_procs.sql): `usp_RankAccounts` computes lift and ranks in one query; `usp_BlockedAccounts` names why an account is left out. A test asserts both match the in-memory code row for row.
- Hold-out is 20%, chosen by a hash of week and account, so reloading cannot move an account between groups.
- Lift is the difference of two proportions with a 95% normal-approximation interval ([`Lift.cs`](src/NotePicker.Api/Lift.cs)).
- Letter checks ([`Letter.cs`](src/NotePicker.Api/Letter.cs)) are pattern rules: length of one card, right name, signature, no offers, no tracking or database language, no numbers missing from the account record.
- Not built: CRM import, saved approvals, sign-in, and sending to a printer or pen robot.
