# Claims checked for README.md

The app ran against PostgreSQL 16 with the built page. A browser script did the Try it steps, and requests were sent straight to the API.

- "Each item to fix has a price." | src/Planner.Api/RecordCheck.cs:20 | Read $397 for the deposit and $132 for the pay difference. Closing the deposit item raised Scenario C from $3,405 to $3,802, a rise of $397. Scenario A rose by $1,011.
- "The server refuses to prepare a filing while a blocking item is open." | src/Planner.Api/Program.cs:80 | Posted a filing to the API with both items open: 409 and the two titles. After closing both items with no document sent: accepted.
- "Each amount shows its steps." | src/Planner.Api/Annuity.cs:110 | Opened the steps of Scenario A and read service, average pay, rate and supplement.
- "All three amounts rise, and Scenario A loses its age reduction." | src/Planner.Api/RecordCheck.cs:63 | Read $1,963, $2,742 and $3,405 become $2,974, $3,103 and $3,802.
- "A line with a bad date, number, plan code or service code is refused." | src/Planner.Api/LegacyExtract.cs:59 | Parsed 30 February, a blank date, pay with a letter and with a space, plan f and blank, service X and m, and two bad lines at once: refused with the first bad line's number.
- "a letter other than a capital Y reads as not paid." | src/Planner.Api/LegacyExtract.cs:46 | Parsed deposit code Q, y and a space: accepted as not paid.
- "Temporary time that does not count is listed, but does not block." | src/Planner.Api/Program.cs:79 | Posted a filing for 101266 with its temporary time item open: accepted. For 100902 with its gap open: 409.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- The Docker build: no image was built.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- The annuity rules were compared with the project's own tests, not with the published handbook.
- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
