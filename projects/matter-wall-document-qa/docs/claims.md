# Claims

Run on a copy of the folder in a scratch directory: `dotnet run` on port 9000 with `LLM_GATEWAY_URL` set to a stand-in endpoint on 9001. Page steps in Chromium, probes with curl.

- "Search runs inside the chosen person's permissions." | src/MatterQa.Api/Search.cs:26 | asked the price as the walled associate and the administrator: not-found, nothing retrieved; as the paralegal: only pages open to that person. Chose the partner with no sign-in and read the price, stated as the limit
- "An ethical wall is checked first." | src/MatterQa.Api/Policy.cs:35 | the walled associate, who is in the corporate group, saw D-101 closed: ethical wall W-1; `dotnet test` WallBeatsGroupGrant passed
- "Access is read again before an answer is shown." | src/MatterQa.Api/Assistant.cs:36 | pressed 3. Wall goes up mid-answer: withdrawn, no citation
- "A model answer needs a real quote." | src/MatterQa.Api/Answer.cs:32 | stand-in answer with 52 million: rejected; "ninety million dollars" with a real quote: shown; reply with a null source: HTTP 500
- "five documents in three matters, and four people." | src/MatterQa.Api/Corpus.cs:32 | read the corpus; the page listed five documents

## Run

- `dotnet test tests/MatterQa.Tests` (10 passed) and `dotnet run`, on the copy. The app run for the probes used the PORT variable on 9000; the printed `--urls` form was run on port 9002.
- Try it steps 1 to 4: driven in Chromium, all as written.

## Not run

- The live address: this session's network refuses the host.
- `docker build`: not run; the README does not print it.
- A real model: only a stand-in endpoint was used.

## Pictures

- pending: docs/main.webp and docs/after.webp

## Unsure

- None.
