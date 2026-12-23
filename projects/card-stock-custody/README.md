# card-stock-custody

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://card-stock-custody-demo.tanglement.dev

![card stock dashboard](docs/screenshot.png)

A company that pays ship crews with prepaid cards keeps stacks of blank cards in offices and on board. Each one has to be accounted for. This app scans them in, moves them between offices and ships, destroys them with a witness, and shows where stock is low or a card has gone missing. The offices, ships and people are invented, and no card numbers are stored.

## Try it

1. Press **Reset sample data**. The dashboard shows 85 cards in stock, 8 in transit and 1 unaccounted for, and **MT Silver Tern** is **Below minimum**.
2. Under **Waiting to be checked in**, press **Check in**. Press **Add sample cards**, press **Remove** beside PC-000066, then press **Check in delivery (7)**. You see *Checked in 7 cards. 1 recorded as missing: PC-000066.*
3. Press **Transfer**. Set **I am at** to *Head office* and **Send to** to *MV Cape Meridian*. Type `PC-000003` in **Card barcode** and press **Add**. It is flagged *held at Rotterdam port office, not here*.
4. Press **Back office**, type `PC-000058` in **Barcode** and press **Search**. You see that card received, sent and reported missing.
5. Press **Scan cards**, then **Show barcodes to scan**. Open the site on a phone, press **Scan cards** and **Use camera**, point it at the first screen, then press **Save receipt**.

## Why it is built this way

- A scan list is saved whole or not at all. One wrong card stops the save and says why, so the records never half-match the box on the desk.
- The database locks the cards being moved, so two people cannot send or receive the same card at once.
- History can only be added to. The database refuses to change or delete a movement.
- The camera reader runs in JavaScript because iPhone Safari has no built-in barcode detector.

## Technical details

- ASP.NET Core 8 Web API in C#, PostgreSQL with hand-written SQL through Dapper and Npgsql. Schema script: `src/CardCustody.Api/Db/001_schema.sql`.
- Vue 3 and TypeScript, built with Vite. Barcodes are Code 128, read by ZXing.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests, all run in CI: xUnit against a real PostgreSQL (rules, flows, simultaneous saves), Vitest for the scan list, Playwright for the main flows, phone width, and a camera read fed from a generated video of a barcode.
- Not included: sign-in and roles (names are typed in), offline scanning, schema migrations. Camera scanning has been tested in Chromium, not on a physical iPhone or Android phone.

```sh
docker build -t card-stock-custody . && docker run -p 8080:8080 card-stock-custody
```

Then open http://localhost:8080. A camera needs localhost or HTTPS.
