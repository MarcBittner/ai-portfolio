# denial-recovery-go-live-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://denial-recovery-go-live-desk-demo.tanglement.dev

![customer board with status, stage and recovery against contract](docs/screenshot.png)

Someone who leads the rollout of a claim denial service to medical practices has to know which practices will miss their go-live date or the money recovery they bought, and why. This desk shows that for each customer, works through the claim file problem that blocks one of them, and shows how the team's pay rule and workload change the picture. The practices, people and claims are invented.

## Try it

1. Press **Reset sample data**. The **Customers** page shows **4 of 8** at risk, the recovery sold against the recovery so far, and your own two deployments that need action.
2. Press **Claim files**. It reads **24 of 50 (48%)** claims matched. Tick **Ignore leading zeros** and **Ignore practice prefix (NG-)**, then press **Run claim match**. It reads **48 of 50 (96%)**, still under the 98% bar.
3. Press **Add to client request list** to get the message asking the client for the two missing claims. Nothing is sent.
4. Press **Customers**, then **Northgate Orthopedics**. Press **Mark received** on the request for the two missing claims and on the training session. Every exit criterion now reads **Met**.
5. Press **Team** and set **Pay on** to **Customer outcomes**: a different person earns the most. Type 12 into **New product rollouts next quarter** and press **Plan capacity** to see **Hire 1 before these start**.

## Why it is built this way

- A customer's stage is worked out from exit criteria, not picked from a list, so nobody can mark a deployment further along than its facts.
- Claim matching reads the remittance file and the practice's export as they arrive. Each cleanup rule is a switch, so you can see what it fixes and what is really missing.
- The recovery target comes from the contract and is compared with the pace of a 90 day pilot, so a renewal problem shows before the window closes.
- The pay rule and the capacity numbers are plain arithmetic shown on screen, so a team can argue with them.

## Technical details

- Python 3.11 and FastAPI (REST API, documented at `/docs`). One HTML page with plain JavaScript, no build step.
- `x12.py` reads the CLP and CAS segments of an 835 file and a CSV claims export. `rules.py` holds stage, risk, pay and capacity rules.
- State is held in memory. It resets on restart and is shared by all visitors.
- Tests (pytest) cover the parser, match rates, stage order, the pay rule, capacity and the API. CI runs them.
- Not included: sign-in, file upload, a database, full X12 validation. Recovery amounts for live customers are fixed sample figures. No language model is used.

```sh
pip install -e . && WEB_DIR=web uvicorn golive.api:app --port 8080
```
