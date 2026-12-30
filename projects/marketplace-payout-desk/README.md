# Marketplace payout desk

Live: https://marketplace-payout-desk.demo.tanglement.ai

After a gateway repeats, loses or delays a message, do the marketplace's books still match the money?

- Match a posted job to vendors by rules that say why, then book one
- Two simulated gateways with different message formats and signatures, one adapter each
- A signed, repeat-safe, order-safe webhook handler, with a switch to the handler as it is often first written
- A double-entry ledger in whole cents, 15% commission, one payout per accepted order, full refunds
- A money check against what each gateway holds, and a reconciliation that reads back what was missed

Python, FastAPI, plain JavaScript. All data is made up, the gateways are simulated, nothing is stored: each request rebuilds the run from its steps.

    ./run.sh setup && ./run.sh test && ./run.sh serve
