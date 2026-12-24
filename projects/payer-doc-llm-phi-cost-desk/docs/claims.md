# Claims

Run on a copy of the folder outside the repository: `dotnet run` on port 8600 with no model, and on port 8612 with `LLM_GATEWAY_URL` set to a small stand-in endpoint on port 8610, driven with Chromium and curl.

- "Recognised identifiers are swapped out before the model call." | src/PayerDoc.Api/Core.cs:61 | stand-in request log for the appeal held [NAME_1], [SSN_1], [MEMBER_ID_1]; pasted lowercase member ID, undashed SSN, ISO date, street address and unlabelled name came through unmasked, stated as the limit
- "The tier comes from fixed rules." | src/PayerDoc.Api/Core.cs:74 | appeal large, eligibility small; a long pasted text on the page stayed middle tier; API with kind prior-auth and 4000 characters went large
- "A reply is checked before it is shown." | src/PayerDoc.Api/Core.cs:97 | stand-in replied "Approve CPT 99999.": rejected; replied "Approve CPT code 99999 for Marcus Liang, SSN 512449087.": accepted, stated as the limit
- "There is a summary without a model." | src/PayerDoc.Api/Core.cs:89 | no gateway: "offline (model unavailable: LLM_GATEWAY_URL not set)"; reply that was a JSON list: offline; reply with empty choices: HTTP 500 and the page did not change
- "The audit row leaves out the document text." | src/PayerDoc.Api/Core.cs:113 | read the row shown on the page: doc_hash, tier, in_tokens, redactions, leak
- "The total saving reads 54.6%." | src/PayerDoc.Api/Program.cs:43 | pressed Run all six documents: "54.6% saved"
- "In the box under Or paste text, type "Patient: Jane Roe, SSN 123456789" and press Process." | src/PayerDoc.Api/Core.cs:25 | typed it and pressed Process: Patient: [NAME_1], SSN 123456789

## Run

- `dotnet test tests/PayerDoc.Tests` (8 passed) and `dotnet run --urls` on other ports, on the copy.
- Try it steps 1 to 5: driven in Chromium; step 5 with no model and with the stand-in.

## Not run

- The live address: this session's network refuses the host.
- Port 8080 itself: ports 8600 and 8612 were used.
- `docker build`: not run; the README does not print it.
- A real model: only a stand-in endpoint was used.

## Pictures

- pending: docs/main.webp and docs/after.webp

## Unsure

- None.
