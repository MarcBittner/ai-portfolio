# Claims behind the README

- "A scan list is saved whole or not at all." | src/CardCustody.Api/Store.Actions.cs:61 | posted a receipt with one card already in stock: 409 and nothing saved
- "It is written in one transaction, and a refused card stops the save." | src/CardCustody.Api/Store.Actions.cs:44 | same probe; xUnit One_bad_card_saves_nothing
- "Two transfers do not both take one card." | src/CardCustody.Api/Store.Actions.cs:39 | xUnit Two_offices_cannot_both_send_the_same_card
- "The database locks the rows of the cards being sent." | src/CardCustody.Api/Store.Actions.cs:36 | read the FOR UPDATE
- "A movement is not edited afterwards." | src/CardCustody.Api/Db/001_schema.sql:47 | ran an update on movements with psql: "movement history is append only"
- "A database trigger refuses an update or delete of a movement." | src/CardCustody.Api/Db/001_schema.sql:45 | same
- "The limit: anyone can press Reset sample data, which removes the movements you made." | src/CardCustody.Api/Seed.cs:27 | read the TRUNCATE; pressed the button on the live address
- "Destruction names a second person." | src/CardCustody.Api/Store.Actions.cs:127 | witness " ANA " for "Ana" got 409, witness "Ana." got 200
- "Scans take stock barcodes." | src/CardCustody.Api/Rules.cs:21 | a 16-digit serial got 409; the same digits as the name were accepted
- "Privacy: there is no field for a card number." | src/CardCustody.Api/Db/001_schema.sql:20 | read the schema and the forms
- "Limits: the server refuses a scan list over 200 cards." | src/CardCustody.Api/Rules.cs:11 | 201 codes got 409; the location limit was read, not run
- "The dashboard shows 85 cards in stock, 8 in transit and 1 unaccounted for, and MT Silver Tern is marked "Below minimum"." | src/CardCustody.Api/Seed.cs:31 | pressed Reset sample data on the live address: 85, 8, 1, Below minimum

## Not run

- The camera read on a physical phone. Playwright ran it here with a generated video, after pointing its config at the local browser in a scratch copy.
- docker build: no Docker daemon here.
- The 40 location limit was not reached.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
