# Claims

The app was built with the .NET 8 SDK, run locally and walked with Chromium. The model was stood in for by a local stub at `LLM_GATEWAY_URL` that sent good, bad and broken replies.

- "2 of 3 checks fail, and all 40 sample invoices are billed wrongly, 247.64 too high in total." | src/BillingDesk.Api/Work.cs:67 | Chromium: Run checks showed "40 of 40 sample invoices billed wrongly, net over by 247.64"
- "The faster query would chase 10971.75 that should not be collected." | src/BillingDesk.Api/Work.cs:86 | Chromium: Run checks on the second change showed 10971.75
- "It would lose 1380.00 of waiting-time charges." | src/BillingDesk.Api/Work.cs:102 | Chromium: Run checks on the third change showed 1380.00
- "Checks decide approval, the model does not." | src/BillingDesk.Api/Program.cs:63 | approve called for all nine change and version pairs: each with a failing check answered 409
- "On **Approve**, the server runs the checks again for that version and refuses it if one fails." | src/BillingDesk.Api/Program.cs:63 | the same nine API calls; in Chromium, Approve on the draft was refused
- "Findings are filtered by rule ID." | src/BillingDesk.Api/Reviewer.cs:27 | the stub named BR-99 and, with billing-rules unticked, BR-01: both were removed and counted
- "Each kept finding is set against the checks." | src/BillingDesk.Api/Reviewer.cs:31 | the stub's findings came back as confirmed (BR-01) and as having no check (STD-01); the unreported BR-02 was named
- "The code on screen comes from the files that are built." | src/BillingDesk.Api/BillingDesk.Api.csproj:13 | read the project file; the page showed the draft's differences in Chromium
- "A missing model does not stop the checks." | src/BillingDesk.Api/Reviewer.cs:54 | with no gateway the panel said so and checks ran; stub replies with status 500, plain text and wrong JSON shapes gave the rely-on-the-checks note
- "The server may wait 60 seconds first." | src/BillingDesk.Api/Program.cs:15 | read the client timeout; not timed
- "**Visitor limit:** decisions are held in memory for 1000 visitors." | src/BillingDesk.Api/Desk.cs:6 | read the code; not run to the limit

## Not run

- Nothing was opened on the live address: this session's network refuses that host. The Try it steps were walked on a local copy.
- A real language model was not used.
- SQL Server was not run, so `BILLING_SQL` and the second half of `ci.sh` are read from the code only.
- The Docker image was not built.

## Pictures

Pending: a script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing kept.
