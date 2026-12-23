# certified-data-cutover

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://certified-data-cutover-demo.tanglement.dev

![parity check showing clinic rows that differ between the old and new platform](docs/screenshot.png)

A company that rents wearable heart monitors is moving its reporting from an old Azure warehouse to Microsoft Fabric. The risk is that the new numbers quietly disagree with the old ones, or that a self-service report exposes patient data. This demo stops an old report being switched off until the new one matches, gets duplicate clinic records fixed by their owner, and checks a report before it is published. All data is invented.

## Try it

1. Press **Reset sample data**. On **Move to Fabric**, under *Monitor rentals by clinic*, press **Run parity check**. It fails: two clinics are split across duplicate accounts.
2. Open **Master data**. Press **Merge** on the two pairs marked *same tax ID*, and **Keep separate** on the pair marked *DIFFERENT tax ID*.
3. Back on **Move to Fabric**, press **Run parity check**, then **Certify model**, then **Retire old report**. All three now succeed.
4. Under *Patient wear hours by month*, press **Run parity check** (it fails on November), **Remove repeated load**, **Run parity check** again, then **Certify model**.
5. Open **Publish gate**. Press **Publish report** to see it blocked, then **Apply required fixes** and **Publish report**. **Audit evidence** lists every step.

## Why it is built this way

- Parity is compared row by row, not on the grand total. Duplicate accounts leave the total correct while each clinic's figure is wrong.
- The server refuses to certify, retire or publish when a rule fails. The screen is not the control.
- A merge needs a matching tax ID. A similar name is only a suggestion, and a person decides.
- Every quality rule is one SQL query shown on screen, with a named owner who sets its threshold.

## Technical details

- Python, FastAPI and SQL. SQLite in memory stands in for both warehouses, so this does not connect to Fabric, Azure or Power BI.
- `store.py` holds the parity queries, quality rules, merge rule and publishing checks. `data.py` builds the invented records. The page is one static HTML file.
- Tests (pytest) cover both parity failures and their fixes, the refused merge, the publishing gate and the audit log.
- Data resets on restart, and visitors share it.
- Not included: sign-in, real connectors, semantic model files, licence and capacity cost.

```sh
docker build -t certified-data-cutover . && docker run -p 8080:8080 certified-data-cutover
```
