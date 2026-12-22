# aws-commit-cutover-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://aws-commit-cutover-desk-demo.tanglement.dev

![commitment forecast with a three month slip](docs/screenshot.png)

A company has promised AWS a minimum spend for three years and is still moving services off Oracle. If the moves run late, it pays twice: once for Oracle, and again for AWS capacity it promised and did not use. This desk shows that cost per contract year, holds each move behind its checks, and shows which savings really lower the bill. The company, clients and figures are invented.

## Try it

1. Press **Reset sample data**. Contract year 2 reads **$96,858 short**, even on plan.
2. Set **Slip open cutovers by** to **3 months**. Year 2 is now **$537,858 short**, and a red banner says the Oracle renewal of $640,000 is triggered by **Points ledger database**.
3. In the **Analytics feed** row, tick **Clients notified** and press **Cut over**. The year 2 shortfall falls to **$461,858**.
4. In the **Points ledger database** row, tick **Data reconciled**, **Load test passed** and **Clients notified**, then press **Cut over**. It is refused: Cardinal Bank rewards has used all of its error budget.
5. Type a reason in **Exception reason** (10 characters or more) and press **Cut over** again. The renewal banner goes away and year 2 reads **$150,142 over**.
6. Under **Savings**, press **Apply** on **Right-size over-provisioned client databases**. It is worth $693,000 on paper but **$546,142** in real money, and year 2 falls short of the commitment again.

## Why it is built this way

- A saving counts only if it leaves the total bill. Total cost is AWS spend, plus any shortfall against the commitment, plus Oracle. Cutting spend while under the commitment saves nothing that year.
- A missing check can never be waived. A client with less than 25% of its error budget left can be overridden only with a written reason, which stays on the service's row.
- The month of a cutover is paid on both platforms, because the old system stays up until the new one has taken the load.
- Only a cutover made this month can be rolled back. After that the Oracle capacity is assumed to be released.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one static page, no database.
- `data.py` holds the sample estate, `model.py` the forecast, gates and savings, `api.py` the routes.
- State is in memory: visitors share it, and it resets on restart or with **Reset sample data**. The slip setting is per browser.
- Tests (pytest, ruff) cover the forecast arithmetic, the Oracle renewal, the cutover refusals, rollback and the API.
- Not included: real billing or Cost Explorer feeds, AWS credentials, sign-in, discounts and credits inside the commitment.

```sh
docker build -t aws-commit-cutover-desk . && docker run -p 8080:8080 aws-commit-cutover-desk
```
