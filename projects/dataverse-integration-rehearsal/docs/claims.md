# Claims in the README and what backs them

- "It reads **Do not sign off this design**: 11,361 records never up to date, 2,032 duplicates, and a last row at 03:33 instead of 02:00." | tests/Rehearsal.Tests/AdvisorTests.cs:22 | that test, and the page read in a browser at 1360 and 390 px. By hand: 1,200 s per 300 s over 470 ms is 8.51 rows a second, so about 168,000 rows need 5.5 hours from 22:00
- "It costs 17.5 build days." | tests/Rehearsal.Tests/AdvisorTests.cs:22 | that test. By hand: 6 + 1 + 2 + 1.5 + 2 + 5
- "The advice drops to 11 days: the plug-in can stay as it is." | tests/Rehearsal.Tests/AdvisorTests.cs:22 | that test, and Try it pressed in a browser. By hand: 6 + 1 + 1.5 + 2 + 0.5
- "The panel turns green, the last row lands at 01:32, and the chart adds a line for the design before." | tests/Rehearsal.Tests/AdvisorTests.cs:22 | that test, and Use this design pressed in a browser
- "Two workers find no order and both create it." | tests/Rehearsal.Tests/SimulatorTests.cs:158 | Show one record pressed on the opening draft: two GET without a match, then two POST
- "In five minutes an application user gets 6,000 requests and 20 minutes of execution time, with 52 calls at once." | src/Rehearsal/Model.cs:46 | compared with Service protection API limits on Microsoft Learn, December 2026
- "A call's time is charged when it starts, the cautious reading." | tests/Rehearsal.Tests/SimulatorTests.cs:88 | that test, which failed while time was charged at the end
- "The failed call is halved until the bad row is alone, parked and replayed." | tests/Rehearsal.Tests/SimulatorTests.cs:45 | that test
- "Designs are tried from the fewest build days upward, and the first one that survives wins." | src/Rehearsal/Advisor.cs:22 | 218 random jobs checked against a full search over the same sizes: no cheaper design passed
- "It tries set sizes: 25, 100 or 200 rows a call and 4 to 192 workers." | src/Rehearsal/Advisor.cs:9 | read the two lists of sizes
- "A step at a deeper level already sits inside the outer step's duration, so the log reader leaves it out." | tests/Rehearsal.Tests/TraceLogTests.cs:10 | that test
- "The server runs the job and writes none of it to disk." | src/Rehearsal/Program.cs:17 | searched the server code for file writes: there are none
- "Recent advice stays in memory, for about 100 jobs." | src/Rehearsal/Program.cs:102 | read the code: the store is emptied past 100
- "The wait after a 429 is the time until usage falls to 90% of the limit." | src/Rehearsal/Simulator.cs:91 | read the code
- "up to 300,000 row changes per job, 72 hours of virtual time, 2 MB per log." | src/Rehearsal/Check.cs:8 | 500,000 changes and a 2.5 MB log sent: both refused
