# timed-out-transfer-resolver

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://timed-out-transfer-resolver-demo.tanglement.dev

![main screen](docs/screenshot.png)

A team sends cash to households by mobile money. Sometimes the mobile money company never answers, so nobody knows whether the money left. Sending again can pay one household twice and leaves less for others. Waiting forever leaves a household with nothing. This demo locks those transfers, asks the provider what happened, sends again only when that is safe, and checks the result against the provider's statement. All households, numbers and amounts are invented.

## Try it

The sample is shared. Press **Reset sample data** first if the screen does not say that 4 transfers got no answer.

1. Press **Send again** on HH-1001. A red message refuses: KES 15,000 may already have left under reference FR1-1001-A, so check with the provider first.
2. Press **Check with provider**. 2 had already been paid, 1 never arrived and 1 is still open. The message says that sending all 4 again without asking would have paid 3 households twice: KES 45,000.
3. Press **Send again** on HH-1003, the one that never arrived. It turns to **Paid** under the same reference.
4. Press **Match with provider statement**. It reads 11 payments on the statement and 11 paid in our ledger, closes the open transfer HH-1004, and says nobody was paid twice.
5. On HH-1005, type `+000 555 0199` in the box and press **Save number and send**. The declined transfer is paid under a new reference, FR1-1005-B, and **Confirmed paid** reads 12.

## Why it is built this way

- No answer is its own state, not a failure. A failed transfer may be sent again. An unanswered one may not, and the server refuses it.
- The attempt is saved before the provider is called, and one database update claims it. A crash leaves a trace to check, and two clicks at once send once.
- A transfer keeps its reference until the provider declines it, so a late answer or a statement line always finds its transfer. The simulated provider does not reject a repeated reference, so preventing double payment is this code's job.
- "No record" is not trusted for the first 10 minutes, and the provider is asked once more just before any resend.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL through psycopg with parameterised SQL, and one HTML page with plain JavaScript.
- `payouts.py` holds the rules. `provider.py` stands in for the mobile money company and commits on its own connection, so money it moved stays moved when our side fails.
- A refused action answers 409. A provider that does not answer gives 424.
- Tests run against a real PostgreSQL: refused resends, the check results, a late payment, a status service outage, a crash between sending and recording, two clicks at once, a corrected number, and a statement with a double or unknown payment.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Not included: a real provider connection, provider callbacks, scheduled checks, second-person approval, sign-in, more than one payment round, schema migrations.

```sh
docker build -t timed-out-transfer-resolver . && docker run -p 8080:8080 timed-out-transfer-resolver
```
