# Claims

- "Each claim is calculated twice." | src/ParityDesk.Api/Core.cs:88 | GET /api/parity on the live page and locally: legacy and ported figures for ten claims, five differ
- "The legacy class and the ported class take the same claim and rule values, and the two results are compared field by field." | src/ParityDesk.Api/Core.cs:92 | read the record comparison `l == n`; dotnet test 13 passed
- "The likely rule is found by trying fixes one at a time." | src/ParityDesk.Api/Core.cs:95 | live tab 2: C-102 and C-103 name R1, C-106 R2, C-107 and C-109 R3
- "Fixes and notes are kept per browser." | src/ParityDesk.Api/Program.cs:13 | local: fix UAT-2 as client t, client u still showed 5 mismatches
- "The T-SQL holds the same rules as a function." | src/ParityDesk.Api/sql/02_functions.sql:1 | read the function; the SQL test was skipped here
- "Press **Apply fix and re-run** on UAT-2." | src/ParityDesk.Api/wwwroot/app.js:71 | live: 4 claims still differ, then all claims match, reset gives 5

## Not run

- The SQL Server tests and `ci.sh`: no SQL Server and no Docker here. Four tests were skipped.

## Pictures

- pending

## Unsure

- none
