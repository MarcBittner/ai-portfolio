# supplier-switch-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://supplier-switch-check-demo.tanglement.dev

![main screen](docs/screenshot.png)

Lenders decide on numbers made from bank transactions, such as average monthly income. When the company that makes these numbers buys its bank data from a new supplier, the same person can suddenly earn 600 dollars more a month on paper, and no error appears. This demo takes the same people's data from both suppliers, finds every number that moved, names the records that moved it, and shows whose loan answer would change. All people are invented.

## Try it

1. Press **See why**. P-014 opens: 3,206.67 a month and the answer no on the current supplier, 3,806.67 and yes on the new one. The one cause is twelve deposits of 600.00 called TRANSFER FROM SAVINGS. **Show JSON** shows each raw record.
2. In the table, switch on **Read money direction from evidence**, **Join pending and posted** and **Do not count own transfers as income**, then press **Compare again**. While the counter runs, press **Stop the calculator**. The process is killed, a new one takes over, and the run ends with all 206 people.
3. Type `P-090` in **Find a person** and open it. The new supplier has no number for income, only the reason "180 of 330 days needed".
4. Press **Switch for those who match**. You get the people who move and the people who stay, with one reason each. **Download the list** saves it.
5. Open the tab **Compare two versions of a definition** and press **See why**. P-052 falls from 3,706.67 to 3,206.67 because a bonus of 6,000.00 is inside one window and outside the other. Edit v2 and press **Compare again**.

**3-minute tour** walks through the same steps.

## Why it is built this way

- **Two languages, one line between them.** The people who write definitions of such numbers write Python, so everything about a number is Python: pairing, own transfers, windows, causes. Reading supplier files, the queue and the page are TypeScript. The importers hand over one form of record, and both sides check that JSON against the same file, `schema/exchange.schema.json`.
- **The direction of money comes from the records.** The public page of the new format says in its text that a debit is positive and shows a negative one in its example. So the importer looks at records whose type has only one possible direction and decides per account. Without evidence, or with mixed evidence, the account is left out and the result says so.
- **Causes are averaged over every order.** Taking causes away one after the other gives other shares in another order as soon as the number is a ratio or a count. There are at most six causes, so all 64 combinations are calculated, and the shares add up to the change to the cent.
- **"No number" is a type, not a number.** The codes for "no records" and "not enough history" raise an error when anything adds, averages or compares them.

## Technical details

- Node.js 22, TypeScript and Fastify for the API, the importers and the run queue. Python 3.11 with PyYAML for the calculator. PostgreSQL for people, raw records, runs and results. React and Vite for the page.
- The formats are the transaction data of [Mastercard Open Finance US](https://developer.mastercard.com/open-finance-us/documentation/products/manage/transaction-data/understanding-transaction-data/index.md) and [FDX as shown by Akoya](https://docs.akoya.com/reference/transactions), plus a plain CSV. Nothing is connected to either company.
- A run is one work item per person, taken with `for update skip locked` and a lease. A key on run and person stops a second result. Each run has its own calculator process, at most three at a time. One more process answers when you open a person or press **Rebuild this result**.
- Each result carries the hashes of the raw records, the importer rules and the definitions. Rebuilding it from the stored raw record must give the same hash.
- The definitions are `defs/v1.yaml` and `defs/v2.yaml`. The rates of the sample's faults are in `sample/rates.json`.
- Runs are removed after an hour. Your own files, at most 5 MB together, stay in memory and are never written to the database or a log.
- Tests: the six people written by hand to the cent, both ways of writing a debit, shares on 500 random pairs of record sets, pairing against trying every pairing, a killed calculator against an undisturbed run, and the API on a real PostgreSQL.
- Not included: sign-in, a connection to a supplier, a credit score, any claim about accuracy on real people.

```sh
docker build -t supplier-switch-check . && docker run -p 8080:8080 supplier-switch-check
```

The same check for a build pipeline. It ends with 1 when an answer or a reason changes, 0 when none does, and 2 when a file cannot be read:

```sh
npm ci && npm run build && pip install -e . && npm run sample -- --out /tmp/sample
python -m switchcheck /tmp/sample/current.json /tmp/sample/new.json --defs defs/v2.yaml
```
