# commercial-margin-forecast-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://commercial-margin-forecast-desk-demo.tanglement.dev

![pricing and margin screen](docs/screenshot.png)

A maker of connectors and sensors sells direct and through distributors. Its commercial team needs to know where discounts give away margin, what demand is coming, which analytics projects have really paid off, and whether an old sales report can be switched off. This desk answers each one on its own tab. All data is invented.

## Try it

1. Press **Reset sample data**. The **Pricing and margin** tab shows 25 of 420 quotes flagged and the margin at stake.
2. Press **Override** on the top quote and type a reason. **Margin leaking** drops by that quote's amount.
3. Open **Demand forecast**. Set **Price change %** to 5 and press **Run scenario**. Revenue falls a little and gross margin rises.
4. Open **Initiative value** and press **Confirm with Finance**. The amount moves from claimed to confirmed.
5. Open **Report migration**. **Retire legacy report** is disabled. Press **Include credit notes**, then **Retire legacy report**.

## Why it is built this way

- A quote is flagged against the usual discount for its volume, channel, segment and family, not against one flat limit. Large orders earn larger discounts.
- The forecast is shown beside its error on six held-back months and beside the plain "same month last year" guess, so a reader can tell whether the model earns its place.
- Only benefit that Finance has confirmed is counted as delivered.
- An old report can be retired only when its totals match the new query, and the server enforces that.

## Technical details

- Python 3.11, FastAPI (`/docs`), pandas. statsmodels does the discount regression (OLS) and the forecast (Holt-Winters). The report comparison is real SQL on SQLite.
- One page of plain HTML and JavaScript. One Docker image. State is in memory, resets on restart and is shared by visitors.
- The price scenario assumes constant elasticity and an average 12% discount off list.
- Tests (pytest, run in CI) cover the flags, override rules, forecast error against the baseline, scenario limits and the retirement check.
- Not included: sign-in, data imports, a real data warehouse.

```sh
docker build -t commercial-margin-forecast-desk . && docker run -p 8080:8080 commercial-margin-forecast-desk
```
