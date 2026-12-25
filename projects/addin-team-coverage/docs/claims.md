# Claims behind the README

- "A release status is worked out from the team." | src/Coverage/Board.cs:70 | picked Marek as out: installer release went from At risk to Blocked
- "Planning a pairing does not close a gap." | src/Coverage/Board.cs:107 | planned a pairing and ticked two checks: release stayed Blocked; third check: two owners
- "New plans and moves keep people within the week." | src/Coverage/Board.cs:98 | pressed Plan pairing on Installers, Licensing and Supported Revit versions from reset: each refused as over 32 h
- "The limit: this does not fix an existing overload, and the sample starts with Marek at 36 hours." | src/Coverage/Board.cs:146 | People table after reset shows 36 of 32 h
- "Work moves to someone who can already do it with review." | src/Coverage/Board.cs:114 | pressed Move on Submittal system integration: went to Noor; dotnet test covers skill and hours
- "Counts the gaps, gives each release a status with the reason, and shows each person's level per area" | src/Coverage/Board.cs:77 | read the page after reset
- "Marks the one-to-one as held today and saves the note, if you typed one. The input takes up to 300 characters" | src/Coverage/Components/Home.razor:171 | read the input's maxlength and LogOneToOne
- "Planning a pairing does not look at who is out, so a plan can name an owner who is away this week." | src/Coverage/Board.cs:92 | with Marek out, planned Installers: Marek teaches Priya
- "Press **Reset sample data**. Three areas have fewer than two owners and two of three releases read \"At risk\"." | src/Coverage/Board.cs:134 | stats line after reset: 3 areas, 2 of 3 releases

## Not run

- Docker build: not printed in the README.
- Log one-to-one was not pressed in the browser; the unit test covers it. The five Try it steps were run on the live address and locally with a local Chromium.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
