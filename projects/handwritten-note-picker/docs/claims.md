# Claims
- "**The model writes one opening line and code writes the rest.**" | src/NotePicker.Api/Letter.cs:14 | read Compose; drafted a letter in the browser with no model
- "**A drafted line that fails a check is dropped.**" | src/NotePicker.Api/Writer.cs:48 | code read; dotnet test (14 passed, 1 skipped); not run against a live model
- "**A rep's edit is checked too.**" | src/NotePicker.Api/Program.cs:54 | "Add a risky line" then approve: stopped with 4 problems; POST /api/approve/8 with "half off twenty percent" returned queued
- "**Weak evidence is labeled.**" | src/NotePicker.Api/Lift.cs:23 | GET /api/results: renewal_due range -10.3 to 15.6 shows "Not proven yet"
- "About 20% of the accounts that would be picked are held back" | src/NotePicker.Api/Week.cs:16 | GET /api/week: 6 to send, 1 held back
- "got a letter in the last 45 days" | src/NotePicker.Api/Domain.cs:36 | GET /api/week listed the reason

- "**Nothing from your visit is stored.**" | src/NotePicker.Api/Program.cs:53 | code read: approve returns the result and writes nothing

## Not run
- SQL Server store and its test: no SQL Server was started. The model path: no gateway was set.
## Pictures
- pending
## Unsure
- none
