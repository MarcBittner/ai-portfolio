# Claims in the README of flow-failure-desk

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

None. Every number in the README is written in the code or the tests.

## Sentences

- "A flow is a small program that passes work between systems, such as sending approved invoices to accounting." | src/FlowDesk.Api/Cases.cs:64 | read the first sample case
- "The flow and its environment are copied before a fix is applied." | src/FlowDesk.Api/Cases.cs:12 | ran a throwaway test on all five cases: flow and environment were the same after fix, replay and promotion
- "A test checks that the live environment of one case stays as it was. It does not check the live flow." | tests/FlowDesk.Tests/DeskTests.cs:37 | read: the test looks at one environment only
- "JSON objects built in C# with System.Text.Json, not read from files" | src/FlowDesk.Api/Cases.cs:42 | read; no file is opened in the API code

## Not run

- Every Try it step was run on the live address, for all five cases. Every command in Run it was run, with the .NET 8 SDK.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows step 1. `after.webp` shows steps 3 and 4. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
