# Claims

Run on 24 December 2026 against `dotnet run --project src/Middleware.Api`, with Chromium for the page and curl for the API.

- "**A replay does not make a second sales order.**" | src/Middleware.Api/StandIns.cs:135 | timed out #1042, replayed it: SO-5002 and the ERP still held 2. xUnit Replay_after_lost_reply_does_not_duplicate_the_sales_order passes
- "**A repeated webhook is ignored.**" | src/Middleware.Api/Orders.cs:48 | pressed Redeliver last webhook: "already received". Break attempt: posted the same order id with a new webhook id, answer Duplicate
- "**An unsigned order is dropped before it is read.**" | src/Middleware.Api/Orders.cs:38 | posted a wrong signature: 401 and no new order. xUnit Webhook_endpoint_checks_the_signature passes
- "**The stock push waits when the shop is busy.**" | src/Middleware.Api/ShopifyClient.cs:52 | pressed Push ERP stock to Shopify: the call list showed "THROTTLED, waited 0.2s and retried" and the push finished
- "It gives up after 6 attempts." | src/Middleware.Api/ShopifyClient.cs:61 | read in the code. The stand-in refills too fast to reach it
- "**A refused stock change is not shown as done.**" | src/Middleware.Api/Desk.cs:90 | the gift card row showed rejected, "Inventory is not tracked for this item.", and a compare afterwards still showed it as drift
- "Order #1042 is marked failed with "ERP did not reply within 10s"." | src/Middleware.Api/StandIns.cs:137 | pressed ERP times out after saving on a fresh reset
- "Press the button Replay #1042." | src/Middleware.Api/wwwroot/index.html:75 | pressed it on the page
- "The order is now posted as SO-5002, and the ERP still holds 2." | src/Middleware.Api/StandIns.cs:136 | read on the page after the replay
- "Order #1043 fails because the ERP has no item for LAMP-H." | src/Middleware.Api/Orders.cs:72 | pressed Unknown SKU after the two steps before it
- "Press Map LAMP-H and then Replay #1043, and it posts." | src/Middleware.Api/Program.cs:71 | pressed both buttons: posted as the third sales order
- "An order without lines gets status 400." | src/Middleware.Api/Program.cs:54 | posted a signed body without lines with curl: 400

## Not run

- Every step on the live address https://shopify-erp-middleware-desk-demo.tanglement.dev: the network policy of the session that wrote this refuses the host. The steps were walked in Chromium against the same code running locally.
- `docker build` with the Dockerfile: no Docker daemon in that session. The README does not print the command.
- Six throttled attempts in a row, and a sale during a stock push: the stand-in shop cannot produce either. Both sentences rest on `ShopifyClient.cs`.

## Pictures

- `docs/main.webp` and `docs/after.webp` are pending. A script adds them later.

## Unsure

- Nothing left. Sentences that could not be shown were removed.
