# Claims in the README of demand-response-settlement-desk

- "A missing meter reading holds that site's payment. The other sites are still settled. The desk does not estimate the gap. It does trust what is loaded: a file with a new value for an hour replaces the old one without a second look." | src/SettlementDesk.Api/Domain.cs:68, src/SettlementDesk.Api/Program.cs:145 | Local app: one site held, two calculated. Sent a CSV with another value for an hour that already had one: accepted, and the site's amount changed on the next run
- "Submitting again after a timeout does not register a site twice. The request carries a key made from the site and the program, and the market answers a known key with the same reference. This market is simulated inside the app, and it loses its first reply on purpose." | src/SettlementDesk.Api/Program.cs:84, src/SettlementDesk.Api/Domain.cs:138 | Local app: first submit timed out, second gave one reference and the accepted count went from 3 to 4. A further submit is refused by the 409 in the same route
- "Program rules are rows in the database. Minimum size, notice, meter interval, baseline days and prices come from the programs table. A new kind of rule, or another baseline method, needs code. No screen edits the rules." | src/SettlementDesk.Api/Store.cs:39, src/SettlementDesk.Api/Db/schema.sql:2 | Changed energy_price in the programs table by SQL and ran the settlement: the amounts changed without a rebuild
- "Each settlement run is added and marked. Earlier runs stay, and each stores a fingerprint of the program rules, meter readings and committed kW. The customer's share is not part of the fingerprint. Reset sample data clears the runs." | src/SettlementDesk.Api/Store.cs:151, src/SettlementDesk.Api/Store.cs:133 | Ran twice: same fingerprint, both kept. Changed a customer's share: payment changed, fingerprint did not. Changed a price: fingerprint changed. Reset: 0 runs left
- "One known mistake in the market statement is recognised. The desk calculates again with the earlier event day left in the baseline. If that explains the difference, it says so. For other differences it reports no known cause." | src/SettlementDesk.Api/Store.cs:142, src/SettlementDesk.Api/Store.cs:145 | Local app: the line that differs is explained by the earlier event day. Read the other branch: it returns "No known cause"
- "Checks each site against each program's rules and registers it with the market" | src/SettlementDesk.Api/Domain.cs:15 | Pressed Check in the local app and read the six checks
- "A shortfall of 170 kW appears." | src/SettlementDesk.Api/Store.cs:69 | Pressed Add outage in the local app: shortfall 170 kW
- "One site matches the market statement, one is held for a missing meter reading, and one differs by $13.79, with a reason." | src/SettlementDesk.Api/Store.cs:135 | Pressed Calculate settlement in the local app: 418.30 against 404.51, a difference of 13.79
- "9 tests cover the baseline, money, eligibility and file rules, and the API on a real PostgreSQL." | tests/SettlementDesk.Tests/RuleTests.cs:4, tests/SettlementDesk.Tests/ApiTests.cs:8 | dotnet test with DATABASE_URL set to a postgres:15 container: 9 passed

## Not run

- The live address: this network refuses it, so the Try it steps were done on a local copy of the same code instead.
- The Docker image: its build installs PostgreSQL from the Debian package server, which this network refuses. The commands under Run it were run as printed.

## Pictures

- docs/main.webp and docs/after.webp are pending: a later script takes them. None were made here.

## Unsure

- Nothing left in the README that could not be shown in the code or a local run.
