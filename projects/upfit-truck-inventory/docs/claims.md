# Claims in the README of upfit-truck-inventory

- "The model only words the listing. Fit, payload and price are worked out in code, and the model gets the finished facts. Without a model, or when it does not answer within 20 seconds, the same facts are shown as a template." | src/UpfitInventory.Api/Listing.cs:21, src/UpfitInventory.Api/Listing.cs:43, src/UpfitInventory.Api/Program.cs:10 | Write listing in the local app without a model: "Template", "No language model is configured." With a stand-in model: the text came from it, the facts from code
- "A draft with a strange number is thrown away. Each number written in digits must be one of the facts for that truck. A number in words, or a true number in the wrong place, gets through. So the note on the page, which says that all numbers and claims were checked, promises more than the check does." | src/UpfitInventory.Api/Listing.cs:32, src/UpfitInventory.Api/Listing.cs:57 | Pointed the app at a stand-in model. "9,000 lb" was rejected. "payload nine thousand pounds" and a payload of 16,500 lb (the weight limit, in the wrong place) were accepted
- "Risky sales words are refused. A list catches words such as warranty, financing, discount and mileage. The list is fixed: a test draft that invented a heated cab was accepted. A person should read a listing before it is used." | src/UpfitInventory.Api/Listing.cs:18 | Stand-in model: a draft with "warranty" was rejected, a draft with "heated crew cab and new tyres" was accepted
- "An agent's rule change meets signed-off answers first. Five answers approved by an upfitter must stay the same, or the change is blocked. A pass only means ready for human review, because five cases do not cover each truck. The three changes on the page are samples, and the live rules stay as they are." | src/UpfitInventory.Api/RuleReview.cs:38, src/UpfitInventory.Api/RuleReview.cs:14 | Local app: 6 in. of slack and dropping the body weight were blocked, 525 lb passed with "ready for human review". Search gave the same trucks afterwards
- "Two buyers do not both get the truck. One SQL statement reserves it, and only if the version is unchanged and no one holds it. The in-memory store does the same under a lock. A reservation has no expiry and lasts until the reset." | src/UpfitInventory.Api/SqlStore.cs:75, src/UpfitInventory.Api/Store.cs:55 | Two buyers at once in the local app: one 201, one 409. The API tests with the race passed in memory (17 passed) and on SQL Server 2022 (23 passed). Read the store: no code releases a reservation except Reset
- "Four trucks match: one ready, one at the upfitter, two that can be built." | src/UpfitInventory.Api/Search.cs:69 | Read the table in the local app after the reset

## Not run

- The live address: this network refuses it, so the Try it steps were done on a local copy of the same code instead.
- Step 3 with a real language model: none was available. It was tried without a model and with a local stand-in that returns fixed drafts.
- docker build, docker run and dotnet test were run. The Docker build ran with this sandbox's proxy certificate added to a scratch copy of the Dockerfile.

## Pictures

- docs/main.webp and docs/after.webp are pending: a later script takes them. None were made here.

## Unsure

- Nothing left in the README that could not be shown in the code or a local run.
