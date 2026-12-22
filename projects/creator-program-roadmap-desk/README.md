# creator-program-roadmap-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://creator-program-roadmap-desk-demo.tanglement.dev

![ranked asks, call quotes and this cycle's plan](docs/screenshot.png)

Someone who owns the product that brands and agencies use to run creator programs has more requests than engineers. This desk puts what customers said on calls next to what they actually do by hand, ranks the requests, and records what ships and what does not, with the reason. All accounts, quotes and numbers are invented.

## Try it

1. Press **Reset sample data**. **Ranked asks** lists seven requests. **More filters in creator search** was asked for by 9 accounts, but only 2 work around it, so it reads **Loud, not lived**.
2. Click **More filters in creator search**, then press **Ship it**. It is refused until you write why usage should be ignored.
3. Type a reason of 15 characters or more in **Reason (needed to say no)** and press **Not now**. It moves to **Not doing, and why**, and a note to the accounts that asked appears, ready to copy.
4. Click **See which free samples turned into posted videos** and press **Ship it**. **This cycle** shows 6 of 12 engineer-weeks used.
5. Under **Log a call**, pick **Juniper Baby (brand)**, **Churn** and the free samples ask, type what they said under **What they said**, and press **Save call**. The ask goes from 3 accounts to 4 and its revenue at risk from $14,400 to $21,600.

## Why it is built this way

- Asking and doing are counted separately, because the loudest request is often one nobody loses time to.
- The verdict and score are plain rules shown on the page, so anyone can argue with a number instead of with an opinion.
- Saying no takes a written reason, and that reason is what the customer reads.
- The server enforces the cycle's 12 engineer-weeks, so adding one thing means removing another.

## Technical details

- TypeScript throughout: a small Node 22 HTTP server with a JSON API, and a React 18 page bundled with esbuild.
- SQLite through `node:sqlite`, held in memory. The evidence table is one SQL query. Data resets on restart, and visitors share it.
- Tests use the Node test runner: the verdict rules, the agency view, the refusals, the capacity limit, call logging and the HTTP routes.
- Not included: sign-in, real product usage events, sending the note, any language model.

```sh
docker build -t creator-program-roadmap-desk . && docker run -p 8080:8080 creator-program-roadmap-desk
```
