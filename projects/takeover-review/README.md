# takeover-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://takeover-review-demo.tanglement.dev

![main screen](docs/screenshot.png)

A small software studio is asked to take over an app that a founder built quickly with AI tools. Before it signs for that code, it wants to know whether one customer can see another customer's records, and what can be deleted. This page loads the app's database into the browser tab, makes two customers, signs in as the first and tries to reach the second one's rows. It reports only what it really reached, with the row, the line that allowed it and a fix. The sample app, its salons and all rows are invented.

## Try it

1. Press **Review the sample app**. The stages appear with their times. The headline says that Salon A reached Salon B's data in 6 places, how many ways were tried and how many could not be checked.
2. In the row `customers`, press **reached** under *member of another salon, read*. You see the statement, the user it ran as, the rows of Salon B that came back and the policy that let them through.
3. Press **Apply and run again**. The cell turns to **kept apart**, and Salon A still sees its own 3 of 3 customers. Then press **Try a fix that locks everyone out**. The tool refuses it, because Salon A lost its own rows.
4. Under *SQL in the server code*, open `app/api/invoices/[id]/route.ts`. Press **Run it as Salon A with Salon B's invoice id**: the invoice comes back. Press **Put in the missing comparison** and run it again: no row.
5. Read *What can go*, then press **Write the note** for the page to the founder. **Download fixes and test** gives the SQL, the changed files and a test for the app's own CI.

**3-minute tour** walks through the same steps. **Try a schema that hangs** shows what happens when a schema never answers.

## Why it is built this way

- **It tries, it does not guess.** Policies, views, functions and grants act together, and only Postgres knows the result. So a real Postgres answers, and a finding needs a row of the other customer that came back or changed. There is no model call, because a guess would be the opposite of the point.
- **Every attempt has a control.** Salon A must be able to do the same to its own row. If neither works, the cell says "nobody can do this". What could not be tried says "not checked" with the reason, and is never counted as safe.
- **No server sees the code.** All work happens in a worker in the tab, and the page's security policy forbids connections to other hosts. That is also why no cloud service is used. The same core runs offline: `node cli.mjs <folder>`.
- **A stuck or dead Postgres is an expected case.** Each stage has 20 seconds. After that the worker is ended, the results so far stay, and the statement is named and can be left out. This build of Postgres answers with silence after it crashes, so a reply without its command tag counts as a crash and not as "no rows".

## Technical details

- TypeScript in strict mode, React and Vite. Postgres is PGlite, in a Web Worker or in Node. The TypeScript compiler API reads the code. Node runs the server and the command line version without a build step.
- `src/core/` has no React and no browser code. `load` runs the migrations, `tenancy` finds the owner of a row, `twins` makes the two customers, `probe` tries tables, views and functions, `queries` follows values into SQL in the code, `reach` finds what nothing uses, `findings` names cause and fix, `note` writes the page. `src/worker.ts` and `src/cli.ts` call it.
- It reads migrations from `supabase/migrations`, `drizzle`, `prisma/migrations`, `migrations` or a single schema file. The surroundings copy what hosted Postgres gives: the browser roles, an `auth` schema and [wide default grants](https://supabase.com/docs/guides/api/securing-your-api). Hosted products [stopped giving those grants to new tables in 2026](https://supabase.com/changelog/45329). The review keeps them, because older tables still have them, and the note says so.
- Tests cover the six faults and the decoys in [docs/SAMPLE.md](docs/SAMPLE.md), a repaired copy with zero findings and the same number of attempts, refused and accepted fixes, schemas in other styles, value tracing, random schemas with and without a hole, the time limit, the downloaded test on both copies, the command line version against the worker, and the server's security header.
- Not covered, and listed in each review where it occurs: SQL from query builders, values that pass from one function to another, and checks made in code after a query. A member is tried with the strongest role only. Unused packages are looked for in `dependencies`, not in `devDependencies`.
- Not included: sign-in, saved projects, a score, other databases, storage buckets.

```sh
docker build -t takeover-review . && docker run -p 8080:8080 takeover-review
```

Without a browser: `npm ci && node cli.mjs sample/grooming-app --out review`
