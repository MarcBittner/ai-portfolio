# Claims

Where each strong sentence and number of the README comes from, and what was run to test it.

- "Read the first screen: 6 libraries were turned away 784 times." | tests/AccessDesk.Tests/ApiTests.cs:28 | dotnet test; 784 added up by hand from log.csv: 428 + 231 + 125
- "It helps two libraries, but the desk stops it: 120 unpaid reads get in." | tests/AccessDesk.Tests/SampleTests.cs:80 | dotnet test; by hand from log.csv: Ellerby 34 + 19, Lowick 28 + 16, Fennick 23
- "A library without a single read this week would open too." | tests/AccessDesk.Tests/SampleTests.cs:82 | dotnet test; log.csv searched for Quillon, no line
- "Go back to 2 signed agreements never reached the site." | tests/AccessDesk.Tests/SampleTests.cs:34 | dotnet test; the step pressed in a browser
- "356 wrong refusals are left." | tests/AccessDesk.Tests/ApiTests.cs:72 | dotnet test; 784 - 428
- "Now it is safe to publish." | tests/AccessDesk.Tests/SampleTests.cs:62 | dotnet test; the step pressed in a browser
- "It says what would break again." | tests/AccessDesk.Tests/SampleTests.cs:67 | dotnet test; the step pressed in a browser
- "The seven tables as text." | src/AccessDesk/Tables.cs:13 | counted in the list and on the screen
- "Each read gets two answers." | src/AccessDesk/Replay.cs:17 | dotnet test; a free article is answered twice as well
- "Limit: if the log names no owner, the registered range has to do." | src/AccessDesk/Rules.cs:75 | dotnet test, RulesTests with an empty network
- "So a preview also tries each library with each title." | src/AccessDesk/Replay.cs:106 | dotnet test; 25 random sites compared day by day
- "The server works the preview out again and refuses a harmful change without a written reason." | src/AccessDesk/Service.cs:59 | dotnet test; published over the API with no reason and with a short one, both 422
- "A late one gets a 409 that says what was published first." | src/AccessDesk/Store.cs:123 | dotnet test, twenty saves at once in memory and in the emulator; two browser tabs
- "Limit: loading tables or a reset starts the desk over without this check." | src/AccessDesk/Service.cs:32 | read in the code
- "If it gives other answers than the site recorded, the screen says not to trust a preview." | web/src/DeskScreen.tsx:37 | dotnet test, Own_tables with a grace period the log was not recorded under
- "Limits: 60 libraries, 120 titles, 3,000 log lines, 12 versions, the first among them." | src/AccessDesk/Store.cs:12 | tables of the largest size loaded in the container at 256 MB, 24 at once, peak 150 MB
- "Private blocks, and blocks wider than /16 (IPv4) or /32 (IPv6), are refused." | src/AccessDesk/Net.cs:67 | dotnet test, NetTests; 10.0.0.0/8 and 0.0.0.0/0 typed in a browser
- "The demo keeps it in memory and drops it after two idle hours." | src/AccessDesk/Store.cs:99 | dotnet test, StoreTests with a clock moved by 121 minutes
- "infra/main.bicep compiles, but it has not been deployed." | infra/main.bicep:1 | bicep build
