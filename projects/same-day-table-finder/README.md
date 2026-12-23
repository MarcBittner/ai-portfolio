# same-day-table-finder

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://same-day-table-finder-demo.tanglement.dev

![search results and a booked table](docs/screenshot.png)

Someone wants a good table tonight, but open tables are spread over several booking platforms, each listing the same restaurant differently. This demo merges three feeds into one vetted list, takes a request in plain words and books each table only once. All venues and guests are invented.

## Try it

1. Press **Reset sample data**, then **Find tables**. The line **Understood as** shows how your sentence was read, and three tables at Osteria Lume appear.
2. Open the page in a second tab. In the first tab press **Book** on the 7:00 PM row. It appears under **Reservations** with a $50 test deposit, and the row disappears in both tabs.
3. Press **Cancel** on the reservation. The table returns, and **Live activity** records it.
4. Under **Editors' list** press **Hide** next to Osteria Lume. It drops out of the results. **Restore** brings it back.
5. Change **What are you after tonight?** to `sushi for 2` and press **Find tables**.

## Why it is built this way

- The database allows one live booking per table. Two people pressing Book together cannot both win, however the requests arrive.
- Every booking carries a request key, so a retry after a dropped connection takes no second deposit.
- A language model only proposes search filters. Party size, budget and time come from your own words by fixed rules, and search still works when the model is down.
- Feed rows that cannot be read, or name a restaurant editors have not approved, are listed with the reason instead of being dropped silently.

## Technical details

- TypeScript on Node.js 22: the built-in HTTP server, server-sent events for live updates, and a plain TypeScript page with no framework.
- PostgreSQL running inside the Node process (PGlite), in memory. A restart reloads the sample data, and visitors share it.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the built-in rules read the request.
- Tests (`node --test`) cover feed merging, request reading, double booking, retries, cancellation, hiding a venue and the HTTP routes.
- Not included: real platform connections, sign-in, real payments, dates other than tonight.

```sh
docker build -t same-day-table-finder . && docker run -p 8080:8080 same-day-table-finder
```
