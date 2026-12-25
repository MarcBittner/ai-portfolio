# Claims

- "Approval opens after a sandbox pass." | src/Packager.Api/Program.cs:28 | dotnet test (approval test); live: Approve and publish on Slate Board
- "The model picks a tool and code checks it." | src/Packager.Api/Planner.cs:46 | dotnet test (model cannot skip the sandbox)
- "The model is told the state, not the note." | src/Packager.Api/Planner.cs:46 | code read of the request body
- "Some orders hidden in a note are cut out." | src/Packager.Api/Preprocess.cs:26 | live: Slate Board line removed
- "Memory is narrow." | src/Packager.Api/Store.cs:34 | live: Kestrel Sync then Kestrel Vault
- "Press **Run the eval**. Copying the closest app without a test publishes 9 broken packages of 24." | src/Packager.Api/Evaluation.cs:10 | live eval table

## Not run

- The Docker image was not built.
- The language model switch was not tried on the live address.

## Pictures

Pending.

## Unsure

Nothing.
