# Move-in Setup Desk

A tenant fills in one form; electric, gas, water and internet are each ordered from a different
provider, and those providers fail in different ways. All tenants, providers and orders are made up.

**Live demo: [provider-setup-desk.demo.tanglement.ai](https://provider-setup-desk.demo.tanglement.ai)**

## What a visitor can do
- Send the move-in form and run one job per utility, reading the log of every try.
- See a lost reply looked up instead of ordered twice.
- As operations, repair an automation whose provider renamed a field; a wrong choice is refused.
- Change how each provider behaves and start over. Follow a four step tour.

## Limits
The providers are simulated in the browser: no real site, API or browser automation is driven, no AI
model is called, and nothing is stored (no database). The role switch shows what each role may do; it
is not sign-in.

## Stack
TypeScript and React, bundled with esbuild (the built files are committed). A small Python server serves them.

## Run
```
npm ci
npm test
npm run typecheck && npm run build
docker build -t desk . && docker run -p 127.0.0.1:8080:8080 desk
```
