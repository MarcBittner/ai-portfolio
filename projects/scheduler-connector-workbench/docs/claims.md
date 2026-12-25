# Claims

Tests (17) and probes run under the .NET 8 SDK container; the Try it steps on the live address.

- "**A reply whose text holds no usable settings falls back to keyword rules.**" | src/Workbench/Drafting.cs:36 | live: a model timeout drafted by keyword rules and said so
- "**A changed number has to appear in the note.**" | src/Workbench/Drafting.cs:101 | local: "1 hour" accepted as 60 minutes
- "**Settings in range are run through eight situations, one of them a normal run.**" | src/Workbench/Drafting.cs:125 | live: eight fault rows listed
- "**The model does not choose the secret reference.**" | src/Workbench/Drafting.cs:62 | read `Parse`, which starts from the default settings
- "**Some passwords are removed before the note is sent.**" | src/Workbench/Drafting.cs:19 | "password: two words" removed the first word; "password Winter2026" was not removed
- "The quick script started 2 runs and loaded 24,960 rows. The engine started 1 and loaded 12,480." | src/Workbench/Simulator.cs:31 | live and local lost-reply runs
- "Sorts five customer requests into settings, features and scripts" | src/Workbench/Product.cs:19 | live table had five rows
- "**Note:** 10 to 1500 characters after outer spaces are cut." | src/Workbench/Program.cs:40 | "short" got 400

## Not run

- None.

## Pictures

- pending

## Unsure

- None.
