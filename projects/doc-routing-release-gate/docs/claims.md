# Claims for review

## Bold claims

- "A change is judged per document type, not only on the average." | src/docgate/evaluate.py:112 | live demo: example lookup rose overall 79% to 83% and was blocked for invoice and claim; the small network passed while breaking 9 documents
- "Scores come from a separate test set." | src/docgate/data.py:106 | read the generator: test lines plus four training lines per type and shared lines; tests/test_gate.py checks no test document is in training
- "Some personal data is masked before a document is classified." | src/docgate/guard.py:3 | ran redact: dotted card number, name, street and undashed 123456789 stayed; a double-spaced card was masked
- "The network runs without PyTorch." | src/docgate/methods.py:70 | installed without torch in a copy of the folder; tests and the live table ran the network

## Numbers

- "Set **Filed right, at least (%)** to 75 and press **Recommend approach**." | web/index.html:17 | ran the step on the live address: all three rows read "yes"

- "It is blocked if overall accuracy falls, one type falls by more than 2 points, or a probe document with orders does not reach a person." | src/docgate/evaluate.py:10 | read the constant and the condition; live demo blocked claim at 93% to 90%
- "It has 200 generated documents." | src/docgate/data.py:106 | live note reads "On 200 test documents"

## Not run

- Nothing. Try it steps 1 to 5 were run on the live address; the web build, both test suites and install were run in a copy of the folder. The MCP server was not started by hand; its tool list is covered by a test.

## Pictures

- pending

## Unsure

- None.
