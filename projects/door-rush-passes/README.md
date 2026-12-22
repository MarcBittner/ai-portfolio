# door-rush-passes

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://door-rush-passes-demo.tanglement.dev

![peak-night checkout and door scanning screen](docs/screenshot.png)

A bar sells skip-the-line passes, and on a game night hundreds of people buy at once, many on a weak phone signal. This demo sells into that burst without selling a pass too many or charging anyone twice, and lets the door keep admitting people when its scanner is offline. All guests and sales are invented.

## Try it

1. Press **Run the rush: safe checkout**. The table shows 120 passes issued out of a limit of 120, with 0 oversold and 0 charged twice.
2. Press **Run the rush: naive checkout**. A second row shows far more than 120 passes and guests charged twice.
3. Untick **Phone has signal**, press **Buy skip-the-line pass** twice, then tick **Phone has signal**. One pass appears. The second send gets the same pass back.
4. Untick **Front door has signal**. Press **Show at front door** and the guest is admitted. Press it again and it says the pass was already used. Press **Show at side door**, which the server confirms.
5. Tick **Front door has signal**. The queued scan is sent, and the pass is flagged as used at two doors.

## Why it is built this way

- The retry key and the seat count are claimed in one database transaction, so a repeated request returns the first pass and the limit holds however many requests arrive together.
- The card is charged after the seat is held, outside the transaction, so a slow payment does not tie up a database connection.
- A pass is signed, and a scanner holds only the public key. It can reject a forged pass with no connection and cannot make one.
- An offline scanner cannot know what another door did. It admits the guest and reports the clash on sync instead of pretending it can prevent it.

## Technical details

- Next.js 15, React 19 and TypeScript. API routes on Node.js. PostgreSQL 15 through `pg` with parameterised SQL.
- Passes are ECDSA P-256 signatures, checked with Web Crypto in both the browser and the server.
- The naive checkout is kept in the code on purpose, as the comparison. Times in the table include waiting for one of 8 database connections.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart.
- Tests: Vitest against a real PostgreSQL for the burst, retry, forged-pass and two-door cases.
- Not included: real payments (the charge is a 15 ms pause), sign-in, a camera scanner, and a service worker. The signal tick boxes stop requests inside the page; they do not cut your real connection.

```sh
docker build -t door-rush-passes . && docker run -p 8080:8080 door-rush-passes
```
