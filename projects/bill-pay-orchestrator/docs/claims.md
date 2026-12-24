# Claims in the README of bill-pay-orchestrator

- "Pressing Pay twice sends the money once. The bill number is the key, so a repeat gets the first payment back. The same invoice under another bill number is a new bill. Only the risk score can stop it, and a product with loose limits lets the copy through." | src/BillPay/Engine.cs:61, src/BillPay/Risk.cs:16 | Local app: Pay again gave the same payment and "Nothing was sent again.". Launched a product with both limits at 100 and paid B-105 after B-101: both were paid, which is the limit stated
- "A lost reply is not sent to another provider. The first one may already hold the money, so the payment waits as Unconfirmed. It stays that way until someone presses Check status. No timer does it for you." | src/BillPay/Engine.cs:128, src/BillPay/Engine.cs:159 | Local app: first provider set to Loses replies, B-102 stayed Unconfirmed with one movement; Check status made it Paid, still one movement. Searched the code: nothing calls CheckStatus on a timer
- "A refused request moves on. The cheapest provider for the market goes first, then the next. After three failures in a row a provider is skipped, and each tenth payment tries it again. If no provider takes the payment, it fails and can be retried." | src/BillPay/Engine.cs:111, src/BillPay/Engine.cs:116, src/BillPay/Providers.cs:17 | Local app: first provider set to Down, B-102 was paid by the second one. xUnit No_provider_fails_cleanly_and_can_be_retried passed
- "A new product is settings, not code. Markets and risk limits differ, while checks, routing and accounting are shared. The risk rules and their points are the same for each product, and the page allows six products." | src/BillPay/Engine.cs:39, src/BillPay/Risk.cs:5 | Launched a product in the local app and paid with it; a bill in a market it does not offer was rejected. Read Score: it takes no product
- "The books are compared with the providers. An entry is written when a provider confirms, and its debits must equal its credits. The comparison counts payments on both sides. It does not compare amounts." | src/BillPay/Engine.cs:195, src/BillPay/Ledger.cs:12 | Local app: 2 movements, 1 paid and 1 waiting read as "Books match providers". Read the comparison: counts only
- "The table shows 6000 requests for 5000 payments during outages, with 0 under Paid twice." | src/BillPay/LoadRun.cs:23 | Pressed Run load test in the local app: 6000 requests, 5000 payments, 1000 repeats, paid twice 0
- "10 tests cover repeats, failover, lost replies, risk limits, products, the load run and the API." | tests/BillPay.Tests/EngineTests.cs:17 | dotnet test: 10 passed
- "Balances per account and currency, and a payment count compared with the providers" | src/BillPay/Ledger.cs:19, src/BillPay/Engine.cs:183 | Read Reconcile: it compares the number of paid and unconfirmed payments with the number of provider movements, and no amounts. xUnit: 10 passed

## Not run

- The live address: this network refuses it, so the Try it steps were done on a local copy of the same code instead.
- Everything under Run it was run. The Docker build ran with this sandbox's proxy certificate added to a scratch copy of the Dockerfile.

## Pictures

- docs/main.webp and docs/after.webp are pending: a later script takes them. None were made here.

## Unsure

- Nothing left in the README that could not be shown in the code or a local run.
