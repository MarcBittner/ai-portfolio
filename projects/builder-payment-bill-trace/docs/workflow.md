# Workflow: paying the next part of a construction loan

One page, for the payment team to read and sign off. The example and its figures are made up.

## Who does what

| Who | Does |
|---|---|
| Builder | Sends the request, the bills and the tradespeople's waivers |
| Inspector | Visits the house and writes a note |
| Reader (a Claude model) | Copies each paper into fields, with the words each field came from |
| Checks (code) | Do every sum and comparison; mark each budget line pay or hold |
| Payment team member | Reads the held lines, approves the lines marked pay |
| Payment team lead | Takes the papers a person must read, and held lines that need a question asked |
| Loan officer | Answers about budget lines and moved money |

## Inputs and systems

- The request: budget lines, work billed for each, the bill numbers, money moved between lines.
- Bills, the inspector's note, lien waivers.
- From the lender's records: the house address, the budget and paid amount of each line, signed changes, and every bill paid on any loan of this builder.

## Steps and decisions

1. The reader reads each paper. Code looks up the quoted words in the paper and adds up the figures. A failed reading is repeated once; a second failure goes to a person.
2. For each line, code asks: Has this work been paid already, on this loan or the builder's other loans? Is the bill for this house? Does the money of the bills cover the line, counting each dollar once? Did the inspector see the work, after it was done? Does the waiver cover the bill? Is there money left in the line, counting only signed changes?
3. Any "no" holds the line, with one question and who answers it.
4. A person approves the lines marked pay. Only then is the release written.

## Handoffs

Builder to payment team (papers). Inspector to payment team (note). Payment team to the builder, tradesperson, inspector or loan officer (the question on a held line). Payment team to whoever sends the money (the release record). In this demo the last step is on paper only: no bank is connected.

## Exceptions

| Case | What happens |
|---|---|
| A paper cannot be read | It goes to the payment team lead; its line is held |
| A new paper arrives | A new version of the request is checked; released lines stay released |
| A held line is later cleared | It is paid in the new version, by a new approval |
| A letter instead of a bill | The line stays held |
| The tool is down | Nobody is paid by the tool; the usual worksheet is used |

## Upstream and downstream

Upstream: the quality of the bill and the inspection date decide how often a line is held. Downstream: a released bill is added to the records that later requests are checked against, so a wrong release would also hide a later double billing of the same work.
