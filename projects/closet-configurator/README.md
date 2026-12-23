# Closet design studio

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://closet-configurator-demo.tanglement.dev

![A four-section closet shown in 3D with its price and fit check](docs/screenshot.png)

A home-organization dealer designs a closet with a homeowner, shows it in 3D and quotes a price. Later the maker changes its board or drawer hardware, and some closets that were already approved can no longer be built. This demo checks every saved design before a catalog update reaches a dealer. The dealers, homeowners and prices are invented.

## Try it

1. Press **Reset sample data**. A four-section closet appears in 3D with an estimate of $1,862 and the line "Fits. Every section can be built." Drag the picture to turn it.
2. Untick **Instanced rendering**. The draw calls rise from 6 to 28 and turn red, over the budget of 20. Tick it again.
3. Set **Wall width** to 144" and the third section's width to 36". It still fits, and the price changes.
4. Open **Release check**. Harbor Storage shows **1 would break**: design D-102 has a shelf that would sag under the new limit. Press **Pin to 2026.1**, then **Publish to Harbor Storage**. Go back to **Design**: your 36" shelf is now marked red.
5. Open **Privacy** and press **Erase personal data** on D-101. The homeowner reads **erased**, the design stays, and the audit log records it.

## Why it is built this way

- One parts list drives both the price and the 3D picture, so the customer is never quoted for something they did not see.
- The server applies the fit rules. A browser that skips them still cannot save a closet that cannot be built.
- A new catalog ships dealer by dealer, and is refused while any saved design would break. An approved closet can stay on its old catalog.
- Identical boards are drawn in one call each (instancing). The counter on screen is read from the renderer, so the budget is checked against real numbers.

## Technical details

- React 18, TypeScript and Three.js, built with Vite. A Node.js 22 HTTP server with no web framework.
- `shared/` holds the catalog, fit rules, geometry and pricing, used by both the browser and the server. `server/` holds the API and the in-memory data.
- Tests (Vitest) cover the fit rules, geometry inside the wall, input checks, the publish gate, dealer separation and erasure. CI runs typecheck, build and tests.
- Not included: sign-in (the dealer id is taken from the request), a database (data resets on restart and visitors share it), load testing, and a real product catalog.

```sh
docker build -t closet-configurator . && docker run -p 8080:8080 closet-configurator
```
