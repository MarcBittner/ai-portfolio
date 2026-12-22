# shopify-erp-middleware-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://shopify-erp-middleware-desk-demo.tanglement.dev

![orders screen with one order stuck after an ERP timeout](docs/screenshot.png)

An online shop sends each order to the business system that ships it (the ERP). When that hand-off fails, orders go missing or get entered twice, and stock on the shop drifts from stock in the warehouse. This middleware shows which order is stuck, why, what to do, and replays it safely. The shop, the ERP and all data are invented stand-ins.

## Try it

1. Press **Reset sample data**. Order #1041 shows **posted** as sales order SO-5001.
2. Press **ERP times out after saving**. Order #1042 shows **failed**, "ERP did not reply within 10s", yet the header says the ERP holds 2 sales orders: it did save it.
3. Press **Replay #1042**. It shows **posted** as SO-5002 and the ERP still holds 2. No duplicate.
4. Press **Unknown SKU**, then **Map LAMP-H**, then **Replay #1043**. It posts as SO-5003.
5. Press **Push ERP stock to Shopify**. Stock rows show **updated**, the gift card shows **rejected** with Shopify's reason, and **GraphQL calls** lists each query, its cost and every throttle wait. Open **SetStock** to read the mutation.

## Why it is built this way

- The Shopify order id is the idempotency key in the ERP, because a lost reply looks exactly like a failure.
- Shopify may deliver a webhook more than once, so the webhook id and order id are both checked, after the HMAC signature.
- The GraphQL client reads the cost fields in each reply and waits for the bucket to refill, instead of retrying blindly.
- A rejected mutation still returns HTTP 200, so `userErrors` is treated as the real result.

## Technical details

- C# on ASP.NET Core 8 minimal API, no third-party packages. One static HTML page.
- `ShopifyClient` sends Admin API GraphQL (`productVariants` with cursor pagination, `inventorySetQuantities`) over `HttpClient`. In this demo the client's handler is an in-process stand-in that returns Shopify's response shape, with a deliberately small rate limit bucket.
- `POST /webhooks/orders/create` verifies `X-Shopify-Hmac-Sha256` and dedupes on `X-Shopify-Webhook-Id`. Set `SHOPIFY_WEBHOOK_SECRET` to change the demo secret.
- Tests (xUnit): redelivery, forged signature, replay after a lost reply, SKU mapping, pagination with throttling and user errors, and the webhook endpoint.
- Not included: a connection to a real shop or ERP, a database (state is in memory, shared by visitors, cleared on restart), sign-in, and a background retry queue.

```sh
docker build -t shopify-erp-middleware-desk . && docker run -p 8080:8080 shopify-erp-middleware-desk
```
