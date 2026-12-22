# menu-channel-publisher

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://menu-channel-publisher-demo.tanglement.dev

![menu publisher screen](docs/screenshot.png)

A restaurant sells the same menu on its website, a delivery marketplace, a kiosk and a menu board. When a price changes or an item runs out, a channel that was not updated takes orders the point of sale (POS) cannot accept. This demo publishes one master menu to every channel, shows which ones are behind, and handles the orders that were rejected. The restaurant, orders and channels are invented.

## Try it

1. Press **Reset sample data**. Every channel is behind on the chicken sandwich price, and order **DM-88217** is **Rejected: PRICE_MISMATCH**.
2. On that order press **Explain with AI** for a root cause note, then **Send to kitchen at price paid**.
3. Press **Publish to all channels**. Under **Publish jobs**, the delivery marketplace is rate limited once and retries. The menu board job fails: one item name is too long.
4. In **Short name for Smoked Brisket Mac & Cheese** type `Brisket Mac` and press **Save and republish**. The first tile reads **0 of 4**.
5. Choose **Delivery marketplace** under **Channel** and **Waffle Fries** under **Item**. Press **Mark sold out** under Waffle Fries, then within a few seconds press **Place test order**. It is rejected as **SOLD_OUT** because that channel has not caught up yet. A few seconds later the same button answers that the item is not offered.

## Why it is built this way

- Publishing is a job in a PostgreSQL queue, claimed with `FOR UPDATE SKIP LOCKED`, so a slow or failing channel never blocks the request that changed the menu.
- A rate limit is retried with backoff. A name the channel cannot accept is not retried, because the same data would fail again.
- A repeated publish joins the waiting job, an unchanged menu is not sent, and a repeated order id is stored once.
- A language model writes the root cause note and code checks that it names the order, channel and item. Otherwise a standard note is shown, and the screen says which one you are reading.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with hand-written parameterised SQL.
- React 18 and TypeScript, built with Vite.
- One background thread works the queue. Each attempt is logged and kept as a job event. `/health` reports queue depth.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL, run in CI. The web app is type checked and built there.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the standard note is used.
- Not included: real partner APIs (the channels are simulated), sign-in, several restaurants, a separate worker process, schema migrations.

```sh
docker build -t menu-channel-publisher . && docker run -p 8080:8080 menu-channel-publisher
```
