# repair-shop-day-board

An auto repair shop's day board, and the release gate for the engineering team that builds it.

**Live demo:** https://repair-shop-day-board.demo.tanglement.ai

## What it shows

A shop runs on repair orders. Each one moves from estimate, to sent, to approved, into the bay, to ready, to paid. The board shows every car in the shop today by stage. For each repair order the code prices the lines (labor hours at the shop rate, parts, shop supplies, tax) and checks it:

- work done on lines the customer never approved blocks the order, and only approved lines are billed;
- an estimate sent more than four hours ago with no answer needs a follow-up;
- a car that is ready but unpaid needs a payment link;
- declined recommended work is logged for the next visit.

Open a repair order and press "Draft the customer text". A small language model writes the text message to the customer. The code then checks every dollar figure in it against the figures it computed. A draft that rounds, guesses or invents a price is rejected and the built-in text is sent instead. The page labels which model answered.

The second panel is the manager's side. Before a change reaches shops, the same rules check the release every time: the estimate, approval and payment flows pass end to end, the change ships behind a flag, the rollback has been rehearsed, someone is on call, QA has signed off, support has notes for shops, and the rollout does not land in the Saturday-morning rush. The verdict is block, review, pass or needs-info. Missing facts give needs-info, never a guess.

All vehicles, figures and releases are fictional.

## Try it (about 3 minutes)

1. Open the live page. Repair order RO-1043 is open: the tech replaced a belt the customer never approved, so the order is blocked and billed on the approved lines only.
2. Press "Draft the customer text". The model asks the customer to approve the extra work; the line under it says whether every figure checked out.
3. Click RO-1044 (ready, unpaid) and RO-1042 (estimate waiting six hours) to see the other flags.
4. In the release gate, click the buttons in order: Ready release, Payment test red, Saturday rollout, Rollback unknown. Edit one fact and press "Run the gate" to watch the verdict move.
5. Press "Run the labelled eval": board pricing, the customer-text checker and the release gate, each against hand-labelled cases.

## Why it is built this way

- Code decides, the model writes. Prices, flags and release verdicts come from tested code; the model only phrases the customer text or explains a failing rule.
- A wrong price in a customer text costs the shop trust, so the checker rejects any figure the code did not compute and any text that leaves out the total.
- Expected totals in the eval were worked out by hand, not copied from the code's output.
- The release gate is plain data in `spec.json`, so a team can change its bar in review.

## Technical details

- Python 3.11, FastAPI, one container, no database, about 256 MB.
- `shop.py`: money in integer cents; labor $165.00/hour, shop supplies 5% of labor capped at $35.00, tax 8.25% on parts and supplies (rounded down); board flags F1-F4; dollar-figure checker for customer texts.
- `core.py` + `spec.json`: release rules (operators lt, le, gt, ge, eq, ne, in, notin, has, lacks), verdict order needs-info, block, review, pass; citation check on the model's explanation.
- `gateway.py`: client for the shared free LLM gateway (`LLM_GATEWAY_URL`); the tier it returns is shown on the page.
- Endpoints: `GET /health`, `/api/config`, `/api/board`, `/api/cases`, `/api/rules`, `/api/eval`, `POST /api/text`, `POST /api/check`.
- Run: `./run.sh setup && ./run.sh serve`; tests: `./run.sh test`; eval: `./run.sh eval`.
