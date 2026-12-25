# Claims

- "A model's draft is checked by code before it is offered." | src/CutoverDesk.Api/Proposer.cs:18 | live: note read "Written by a language model, then checked by code"; local with no endpoint: built-in search for four organizations
- "The server holds a move until parity is clean." | src/CutoverDesk.Api/Desk.cs:146 | local: cutover before a parity run returned 409 "run the parity check first"
- "Parity compares decisions, not claim names." | src/CutoverDesk.Api/Desk.cs:108 | local: parity gave 48, 72, 72 and 24 checked; kinds gains and loses
- "The prompt holds role names and permissions." | src/CutoverDesk.Api/Proposer.cs:62 | read Ask: role names and permission lists only; x-visitor-id header at line 72
- "All 48 requests now match and the row shows "ready"." | src/CutoverDesk.Api/Desk.cs:100 | live walk: 48 requests, 0 different after the fix
- "**State:** kept in memory and shared by all visitors." | src/CutoverDesk.Api/Program.cs:6 | read: one Desk singleton

## Not run

- A model endpoint locally: none set. The model path was seen on the live address only.

## Pictures

- pending

## Unsure

- none
