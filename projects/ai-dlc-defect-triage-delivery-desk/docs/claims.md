# Claims behind the README

- "Code decides the verdict." | src/DeliveryDesk.Api/Core.cs:68 | pressed the guided buttons on the live page; verdicts appear with the model box unticked
- "A missing fact gives needs-info." | src/DeliveryDesk.Api/Core.cs:68 | removed lead_time_days from a blocked team on the live page: verdict went from BLOCK to NEEDS-INFO
- "Citations are checked." | src/DeliveryDesk.Api/Core.cs:103 | mock model service: a reply citing [R99] was marked rejected and still returned; a reply with a false sentence citing [R5] was marked valid
- "The model is asked only about failures." | src/DeliveryDesk.Api/Explain.cs:44 | read the branch; the unit test for a passing team never calls the model
- "This page checks a team's numbers against 16 written rules and shows which ones fail." | src/DeliveryDesk.Api/spec.json:31 | GET /health reports 16 rules
- "Runs the 22 sample teams and shows recall and precision for each verdict" | src/DeliveryDesk.Api/Evaluate.cs:13 | pressed Run the labelled-case eval on the live page; GET /health reports 22 cases
- "the 22 sample teams are 10 block, 8 review, 2 pass and 2 needs-info." | src/DeliveryDesk.Api/Evaluate.cs:13 | counted expected values in spec.json and read the eval table
- "Data:** the 22 sample teams are 10 block, 8 review, 2 pass and 2 needs-info." | src/DeliveryDesk.Api/Evaluate.cs:13 | counted expected values in spec.json and read the eval table
- "Tests:** `dotnet test tests/DeliveryDesk.Tests` currently reports 15 passed and 1 failed." | tests/DeliveryDesk.Tests/Tests.cs:32 | ran dotnet test on a copy: Passed 15, Failed 1, total 16
- "A call that takes more than 100 seconds is given up." | src/DeliveryDesk.Api/Program.cs:7 | read the client timeout, not waited for

- "Press **Healthy team**, change `change_failure_pct` in the **Facts** box to 20, and press **Run the check**." | src/DeliveryDesk.Api/Core.cs:68 | done on the live page: BLOCK on R5 with change_failure_pct = 20

## Not run

- Docker build: not printed in the README.
- The 100 second timeout was not waited for. All five Try it steps were run on the live address with a local Chromium; the model there answered from its fallback tier and was marked verified.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
