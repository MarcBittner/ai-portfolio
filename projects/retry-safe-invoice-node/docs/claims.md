# Claims in the README, and what was run

Numbers were worked by hand from the sample orders in `src/run.ts`: billed twice is SO-1002 $1,250 + SO-1003 $890 = $2,140. Never invoiced is SO-1004 $2,100 + SO-1005 $675 = $2,775.

- "A red banner reads "Not safe to hand over: $2,140 billed twice, $2,775 never invoiced."" | tests/headline.test.ts:19 | npm test; pressed the button in the container
- "Five orders are invoiced once." | tests/run.test.ts:26 | npm test; pressed the button in the container
- "The banner turns green: "Ready to hand over: 6 orders, 6 invoices."" | src/headline.ts:12 | replayed SO-1005 in the container with US-47-2210
- "Such an answer does not say whether the invoice was written, and this ERP cannot reject a repeat by itself." | tests/run.test.ts:73 | npm test: a second create for the same order writes a second invoice
- "Two copies of one message can run at the same moment, so "check, then create" is not enough." | tests/run.test.ts:70 | npm test
- "After a timeout or a server error, the node looks the order up before it creates." | tests/node.test.ts:35 | npm test, with a scripted ERP for the server error
- "A claim with an unknown outcome is reopened only for a lookup." | tests/node.test.ts:54 | npm test
