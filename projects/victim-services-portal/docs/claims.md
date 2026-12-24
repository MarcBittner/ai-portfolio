# Claims

- "Claim rules live in plugins." | src/VictimPortal.Web/Data/Plugins.cs:15 | dotnet test: 14 passed
- "A new claim is checked for the person's own case, a known expense type and a date between the incident and today." | src/VictimPortal.Web/Data/Plugins.cs:24 | read; dotnet test passed
- "A release writes notices." | src/VictimPortal.Web/Data/CustodyFeed.cs:26 | live: Send custody update reported two victims notified
- "Claims move in fixed steps." | src/VictimPortal.Web/Data/Plugins.cs:66 | live: In review then Approved; dotnet test passed
- "The claim form comes from a definition." | src/VictimPortal.Web/Data/Content.cs:20 | live: Spanish form showed translated choices
- "**Data layer:** create, update and retrieve, with plugin stages on create and update, and part of FetchXML." | src/VictimPortal.Web/Data/OrgService.cs:1 | live: Run query returned 2 records
- "**Input:** XML with a document type definition is refused." | src/VictimPortal.Web/Data/FetchXml.cs:19 | read; dotnet test passed

## Not run

- none: live steps walked; `dotnet test` and `dotnet run` run here (listening on localhost:5000).

## Pictures

pending

## Unsure

none
