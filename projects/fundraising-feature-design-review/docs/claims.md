# Claims

- "Findings come from written rules, not a model." | src/FundDesk.Api/Reviews.cs:55 | read Reviews.cs; no model package in the csproj
- "The rules only look for certain text anywhere in the document, even inside longer words, so a page of keywords with no design is approved." | src/FundDesk.Api/Reviews.cs:69 | live: a one-line document of the keywords was approved
- "Each code comment explains itself." | src/FundDesk.Api/Reviews.cs:86 | live: four comments, each with why and try
- "One submission key records one gift." | src/FundDesk.Api/Gifts.cs:40 | live: with a key, gift #1 returned three times; dotnet test 15 passed
- "Money is stored as whole cents." | src/FundDesk.Api/Gifts.cs:83 | live schedule 33.34, 33.33, 33.33; dotnet test Installments_sum_to_the_pledge passed
- "Seven findings appear, two of them marked as blockers." | src/FundDesk.Api/Reviews.cs:55 | live, first draft reviewed
- "Round 2 is approved and shows 7 resolved." | src/FundDesk.Api/Reviews.cs:27 | live, revision reviewed
- "A pledge of $100.00 over 3 months splits into 33.34, 33.33 and 33.33." | src/FundDesk.Api/Gifts.cs:83 | live, Make schedule
- "Checks an edited or pasted document against seven written rules" | src/FundDesk.Api/Reviews.cs:55 | counted
- "a parallel loop submits for 40 donors, then a second loop submits again with the same keys." | src/FundDesk.Api/Scenarios.cs:38 | live rush run: 40 gifts; code read

## Not run

- `docker build`: images are not built on this machine.

## Pictures

pending

## Unsure

none
