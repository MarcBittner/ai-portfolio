# Claims behind the README

- "The server owns the filing rules." | app/models/filing_rules.rb:19 | submitting an empty draft got 422 (spec and probe)
- "The first submit and the approval both run them, whatever the page sends." | app/models/application.rb:30 | over HTTP: set a too-recent date while evidence was requested, "I have added it" returned submitted (the stated limit), approve got 422
- "A save carries a version number." | app/models/application.rb:22 | saves with an old version, with the same or new answers, and with a future version got 409
- "Submitting twice files once." | app/models/application.rb:26 | submitted twice: 200 both times; the spec counts one history entry
- "The record is locked while its status changes, and a repeat while it waits for review returns the filed application." | app/models/application.rb:27 | read the branch; same probe
- "Failed checks are counted by question." | app/controllers/api/applications_controller.rb:35 | a submit of an empty draft left the counts unchanged; db/seeds.rb adds the starting counts
- "Privacy: anyone can press Officer view and read the submitted applications, so type no real details." | app/controllers/api/sessions_controller.rb:5 | a fresh session posted role officer and got 200
- "Qualifying: five years as a permanent resident, or three if married to a citizen, with filing allowed 90 days early." | app/models/filing_rules.rb:10 | the Try it steps and the RSpec rules tests
- "At about 500 applications the demo stops taking new ones." | app/controllers/api/applications_controller.rb:2 | read the branch, not run

## Not run

- docker build: no Docker daemon here. The README does not print it.
- The 500 limit was not reached.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
