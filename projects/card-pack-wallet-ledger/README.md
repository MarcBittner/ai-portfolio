# card-pack-wallet-ledger

A wallet for a collectibles app that sells digital packs of real cards. You deposit money, rip a pack, keep the card in the vault, ship it, sell it back or withdraw. Every cent moves through a double-entry ledger, and the page shows that the books still balance after every click.

**Live:** https://card-pack-wallet-ledger.demo.tanglement.ai · Fictional money and cards.

![Wallet, failure scenarios and processor reconciliation](docs/screenshot.png)

## Try this (about 3 minutes)

1. **Rip a pack.** Add $50, buy a pack, sell the card back. Each step appears in the journal as debits and credits.
2. **Try to break it.** Send the same deposit webhook five times, fire 20 purchases at once, sell one card eight times. A naive balance-only wallet is shown beside the ledger so the difference is visible.
3. **Match the payment processor.** Five mismatches are waiting: a deposit whose webhook never arrived, a fee taken out of a settlement, a chargeback, a payout still marked pending, and a message that tries to talk the AI into crediting $5,000. Ask for a fix, read the proposed journal entry, approve it.

## How money stays correct

- **One request, one effect.** Every money operation carries an idempotency key. A retry gets the first result back. The same key with a different amount is refused.
- **No double spend.** The write lock is taken before the balance is read, so two purchases cannot both see the same dollar.
- **Nothing is edited.** The database refuses updates and deletes on ledger entries. A mistake is fixed by posting a correcting entry.
- **Withdrawals are held, then settled.** Funds move to a pending account when requested and leave only when the processor confirms.

## Where the AI is, and where it is not

The AI reads the processor's free-text memo and names one action from a fixed list. Code computes every amount and builds the journal entry. If the model proposes an action that does not fit the mismatch, code rejects it and says so. A person approves before anything posts. If no model answers, fixed rules propose the action and the page labels it.

## Technical details

- Python 3.11, FastAPI, SQLite (one database per visitor), a single static page.
- Amounts are integer cents. Debits are positive and credits negative, so every journal sums to zero.
- Model calls go through a shared free-tier LLM gateway (`LLM_GATEWAY_URL`).
- Run: `pip install -e .[dev] && ./run.sh`, then open http://localhost:8080. Tests: `pytest -q`.
- Not covered: real payments, identity checks, authentication, a multi-node database. On Postgres the same guarantees would come from row locks and a unique index on the key.
