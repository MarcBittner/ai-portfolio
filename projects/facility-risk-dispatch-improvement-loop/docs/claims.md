# Claims

- "The rank is a sum you can check." | src/FacilityDesk.Api/Core.cs:66 | walked: SR-501 170 = 100+50+20
- "A load that misses one of four checks is quarantined." | src/FacilityDesk.Api/Core.cs:46 | dotnet test 12 passed; table on live
- "A rising trend can put a machine in the queue." | src/FacilityDesk.Api/Core.cs:37 | live table and queue agreed
- "Findings come with a countermeasure written in advance." | src/FacilityDesk.Api/Core.cs:94 | read; live showed three
- "The page only reads, so visitors cannot change them, and there is no sign-in." | src/FacilityDesk.Api/Program.cs:6 | only MapGet routes
- "A safety request scores 100, plus 10 for each severity step, plus a site weight." | src/FacilityDesk.Api/Core.cs:66 | walked

- "`/api/dispatch` takes an optional `site` and answers 404 for an unknown one." | src/FacilityDesk.Api/Program.cs:20 | GET with site=x answered 404

## Not run

## Pictures
pending

## Unsure
