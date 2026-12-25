# Claims

- "The draft is checked for student names." | src/HandoffDesk.Api/Drafts.cs:22 | dotnet test, 15 passed (dropped name is rejected)
- "Some success claims are refused." | src/HandoffDesk.Api/Drafts.cs:28 | read the list of four phrases
- "A rejected draft is replaced by a template." | src/HandoffDesk.Api/Drafts.cs:34 | local run showed the template; live showed a model draft
- "Replaying a finished step does not record it again." | src/HandoffDesk.Api/Stores.cs:55 | replay this student wrote 0 records; tests also run against SQL Server 2022
- "Eighteen admitted students for a term called Spring B, six of them blocked at the start." | src/HandoffDesk.Api/Domain.cs:56 | live banner showed 6 of 18
- "Two of the causes need a fix before a replay works." | src/HandoffDesk.Api/Desk.cs:22 | replay before fix stayed blocked
- "The banner drops to 3." | src/HandoffDesk.Api/Desk.cs:36 | walked on live

- "By default everything is kept in memory, only the latest 60 log lines per student, and a restart clears it." | src/HandoffDesk.Api/Stores.cs:19 | second reader saw an early line dropped

## Not run

## Pictures
pending

## Unsure
