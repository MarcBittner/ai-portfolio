# Claims in the README of service-request-decision-desk

- "The app leaves the participant's name out of the prompt. The model writes [NAME], and the server puts in the first name afterwards. The reason for a denial is sent as typed. If you type a name there, the model sees it." | src/RequestDesk.Api/Domain/Letters.cs:70, src/RequestDesk.Api/Domain/Letters.cs:83 | NUnit NameIsNeverSentToTheModelButIsInTheLetter passed. Logged the prompt with a stand-in model: no name. Typed the name in the denial reason: it was in the prompt, which is the limit stated
- "A draft has to pass fixed checks. Code looks for the decision, the service and the word appeal, and refuses diagnosis codes, phone numbers, links and blanks. It looks for words, not meaning. In a trial, There is no appeal. passed, so a person still has to read the letter." | src/RequestDesk.Api/Domain/Letters.cs:49 | Stand-in model: drafts without "appeal", with I10.9 or with a phone number gave the template. A draft with "There is no appeal." was accepted
- "A failed draft falls back to a template. The desk then shows the standard letter and says why. The template carries your reason word for word, and that text is not checked." | src/RequestDesk.Api/Domain/Letters.cs:77, src/RequestDesk.Api/Domain/Letters.cs:80 | Local app without a model: "Standard template (no model available)". With a bad draft: the template and the reason. Read Write: the template does not go through Problems
- "No decision before the reviews are in. The server refuses it, not only the disabled buttons. It also refuses a denial without a reason, a second extension, and an extension after the deadline. There is no sign-in, so any visitor can sign for a reviewer." | src/RequestDesk.Api/Domain/Models.cs:52, src/RequestDesk.Api/Domain/Models.cs:53, src/RequestDesk.Api/Domain/Models.cs:41 | Sent the calls past the page: decide with missing reviews 409, second extension 409, extension after the deadline 409. Deny without a reason in the local app: refused
- "The rewrite is compared with the page it replaces. The old rule skipped weekends, while the deadline counts calendar days. Both run side by side on the same dates. This covers the due date only, on made-up requests." | src/RequestDesk.Api/Domain/Clock.cs:9, src/RequestDesk.Api/Program.cs:69, legacy/ServiceRequest.aspx.cs:11 | Opened Rewrite check in the local app: 8 of 14 dated later by the old rule on that day. NUnit DeadlineCountsCalendarDaysWhereTheOldPageSkippedWeekends passed
- "12 NUnit tests cover dates, reviews, extension, letter checks and the API." | tests/RequestDesk.Tests/RulesTests.cs:16 | dotnet test: 12 passed

## Not run

- The live address: this network refuses it, so the Try it steps were done on a local copy of the same code instead.
- Step 4 with a real language model: none was available. It was tried without a model and with a local stand-in that returns fixed drafts.
- Everything under Run it was run. The Docker build ran with this sandbox's proxy certificate added to a scratch copy of the Dockerfile.

## Pictures

- docs/main.webp and docs/after.webp are pending: a later script takes them. None were made here.

## Unsure

- Nothing left in the README that could not be shown in the code or a local run.
