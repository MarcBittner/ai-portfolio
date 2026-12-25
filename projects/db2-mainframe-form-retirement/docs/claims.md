# Claims checked for README.md

The app ran with `dotnet run` and a browser script did the Try it steps.

- "Four fields are compared, not only the totals." | src/CutoverDesk/Domain/Desk.cs:117 | Read the 8 differences: vendor 1, fund 1, amount 2, paid date 3, missing row 1. The code has no check for tax ID, service date or status.
- "The new form writes the old record." | src/CutoverDesk/Domain/Desk.cs:192 | The page shows Same on 3 of 3 captured entries. A test compares them too.
- "Three captured entries give the same 83 characters as the mainframe wrote." | src/CutoverDesk/Domain/Desk.cs:197 | Counted the fields: 8, 30, 9, 11, 10, 10, 4 and 1.
- "The person who enters a voucher does not approve it." | src/CutoverDesk/Domain/Desk.cs:170 | Approved as the clerk: refused. As the supervisor on the clerk's voucher: approved.
- "It lists 8 differences, such as a credit loaded as a charge and a row that is missing." | src/CutoverDesk/Domain/Desk.cs:69 | Read in the page. After the reload: no differences.
- "The converter lists some of what needs a person." | src/CutoverDesk/Domain/Db2Converter.cs:22 | Converted LISTAGG and DAYS() on its own: flagged. WITH RS: not flagged.
- "It does not flag a `MERGE`." | src/CutoverDesk/Domain/Db2Converter.cs:22 | Converted a plain MERGE: unchanged, nothing flagged. One in small letters with CURRENT DATE in it: the date was rewritten, nothing flagged.
- "It does not flag a month taken off `CURRENT DATE` either: it rewrites half of it, and the result is not valid T-SQL." | src/CutoverDesk/Domain/Db2Converter.cs:15 | The result was CAST(SYSDATETIME() AS date) - 1 MONTH, nothing flagged. The same for current date  +  2 YEARS in small letters with extra spaces. That it is not valid T-SQL was judged by reading, not run.
- "tax IDs are masked on saved vouchers and in the audit trail." | src/CutoverDesk/Views/Home/Form.cshtml:45 | Saved 000481516 and "12-3456789 " with a space after it, then searched the five pages for nine-digit numbers: none in the audit trail or on the saved vouchers.
- "The entry form shows the full number, and opens with an invented one filled in." | src/CutoverDesk/Controllers/HomeController.cs:40 | Opened the form: 000481516 in the field. A refused entry showed the number as typed.

## Not run

- A live demo: there is none. The project is not in scripts/live-urls.json.
- The converted queries on SQL Server: no server was available.
- The Docker build: no image was built.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- Nothing is left open in the README text.
