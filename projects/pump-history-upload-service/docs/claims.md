# Claims checked for README.md

The service ran against PostgreSQL 16. A browser script did the Try it steps, and requests were sent straight to the API.

- "Sending history again adds no copies." | src/PumpHistory.Api/Database.cs:33 | Sent the sample day twice: 0 new, 292 already stored. Sent one batch of 288 six times at once: one upload stored them, the others counted 288 as already stored.
- "A changed record does not replace the stored one." | src/PumpHistory.Api/UploadService.cs:80 | Sent the changed old record sample: 291 already stored, 1 changed, needs review. Sent a changed record with a new one: 1 stored, 1 changed.
- "An unreadable record holds back its whole batch." | src/PumpHistory.Api/Domain.cs:25 | Sent the mixed units sample: 0 of 292 stored, record 147 named. After the parser change and a replay: 292 stored.
- "Low coverage hides the percentages." | src/PumpHistory.Api/Domain.cs:63 | Sent 100 readings: coverage 34.7, no percentages in the report.
- "The queue shows 292 new records, and the report shows time in range." | src/PumpHistory.Api/SampleData.cs:25 | Read in the page: 288 readings, 3 insulin records and 1 alarm.
- "The new row has 0 new records and 292 already stored." | src/PumpHistory.Api/UploadService.cs:87 | Read in the page.
- "The report warns that 60 records are missing." | src/PumpHistory.Api/SampleData.cs:16 | Read in the page: numbers 101 to 160.
- "The row reads "Dead letter" and names record 147." | src/PumpHistory.Api/Domain.cs:32 | Read in the page.
- "`docs/design.md` lists eight requirements." | docs/design.md:16 | Counted the rows.
- "Started as above, it writes the address of each request to its console log, with the patient ID if the address holds one." | src/PumpHistory.Api/Program.cs:63 | Asked for the report of patient-101 and of PATIENT-101 (404): both addresses are in the log. Sent an upload for patient-777 in the request body: the address is logged, the ID is not.
- "there is no sign-in, and the service does not record who asked." | src/PumpHistory.Api/Program.cs:45 | Sent a request with a user name in a header: the name is not in the log. The code stores no caller.
- "Time in range, missing records, bolus insulin units and a chart of the last day" | src/PumpHistory.Api/wwwroot/app.js:33 | Read in the code: the report shows bolus units and no other insulin figure.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- The Docker image and the Helm chart: neither was built or installed.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- docs/design.md and a code comment say an upload is kept exactly as received. A test request with an extra field beside the records lost that field, so the README says less.
- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
