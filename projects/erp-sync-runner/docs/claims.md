# Claims

- "A retry does not write a value twice." | src/SyncRunner/Store.cs:52 | walked a run with a dropped connection; dotnet test 12 passed
- "A bad record stops on its own, with its reason." | src/SyncRunner/Store.cs:59 | run showed 1 rejected and the rest written
- "A sync run does not write a large price drop." | src/SyncRunner/Rules.cs:21 | walked: Support refused, Account manager approved
- "Retry counts and waits are configuration." | src/SyncRunner/pipelines.json:5 | read pipelines.json and Engine.RunStep
- "It sees $55.10 each and 0 in stock, with a note that a newer price is held." | src/SyncRunner/Rules.cs:28 | walked on live
- "The price becomes $29.45 each." | src/SyncRunner/Rules.cs:28 | walked on live
- "A newer price that is above zero and more than 20% under the known one leaves the old price in place." | src/SyncRunner/pipelines.json:8 | walked on live
- "The buyer check takes 5% off from 24 units and 10% off from 72." | src/SyncRunner/Rules.cs:28 | read

## Not run

## Pictures
pending

## Unsure
