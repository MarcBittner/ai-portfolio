# Large-client performance budget check

Three clients share one payroll database (200, 4,000 and 40,000 employees, all made up). Pick a task, choose fixes and measure it. A release is blocked when a client is over the work budget, needs more than one query, or gets a different answer than before the fixes.

- **Pay register, last page:** `OFFSET` against paging by key, with and without a covering index.
- **Check before the run closes:** one query per employee against one set query.
- **Year-to-date gross:** a function on the date column against a date range; stored totals that miss a correction.

`src/` is a .NET 8 Web API on SQLite (standing in for SQL Server), `web/` is React exported as static files, `tests/` is xUnit.

```
dotnet test tests/PayRun.Tests
docker build -t pay-run-budget-desk .
```

The container listens on `PORT` (8080).
