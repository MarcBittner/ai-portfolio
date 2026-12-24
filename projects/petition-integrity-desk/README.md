# Petition Integrity Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://petition-integrity-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A campaign that collects signatures online must show that each one comes from a real person who
signed once and was allowed to sign. This desk checks signatures, holds the doubtful ones for a
person to decide, and keeps a record that shows if someone changed an entry later.

**Live demo: [petition-integrity-desk-demo.tanglement.dev](https://petition-integrity-desk-demo.tanglement.dev)**

The petition, the signers and the attacks are all invented.

![The four totals after launch night, with the reasons and the review queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/petition-integrity-desk/docs/main.webp)

## Try it

1. Press **Run launch night**. Of 499 attempts, 123 count, 76 wait for a person and 300 are refused. **Why signatures were not counted** lists the causes.
2. Press **Fill sample signer**, then **Sign petition**. You get "Counted" and a receipt. Press **Sign petition** again, and it is refused as already signed.
3. Press **Check receipt** to find your entry. Then press **Approve** on the first row of **Review queue**, and the verified total goes up by one.
4. Press **Tamper with a record**, then **Verify ledger**. It names the broken entry. Press **Restore record** and verify again.
5. Press **Take identity vendor offline**, change **Full name** and sign. The answer is "Held for review", and the verified total does not move.

## What it does

| Part | What it shows |
|---|---|
| **Verified signatures** | The total that counts, beside the held, the refused and the attempts |
| **Sign the petition** | A form with a sample signer, and a lookup for receipts |
| Reasons | Why signatures did not count, with a number for each cause |
| **Review queue** | Up to eight held signatures to approve or refuse |
| **Public record** | The latest ledger entries, with buttons to alter one and to verify the chain |

## Why it is built this way

- **One person counts once, if the details match.** Name, birth date, address and state become a keyed fingerprint, so capital letters and punctuation do not matter. Spelling does: "12 Oak St" and "12 Oak Street" count as two people.
- **An outage makes signatures wait.** If the identity check is down, signers held for that reason cannot be approved yet. Suspected takeovers are tested first, so a reviewer can still approve those. Once it is back, a reviewer can approve them, but the desk does not run the check again.
- **A flood is refused at the door.** After 20 requests in a minute, one network address gets no identity check and adds no entry to the record. The limit is per address, so the same flood from many addresses passes this step.
- **A changed entry breaks the chain.** Each entry holds the hash of the one before it, and **Verify ledger** recomputes them. Someone who can rewrite the whole record can also rebuild the chain.
- **A suspected takeover does not use up the real person's signature.** The owner can still sign. If a reviewer then approves the held one too, that person counts twice.

![The ledger check naming the entry that was changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/petition-integrity-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|visitor cookie| A[FastAPI]
  A --> D[One desk per visitor, in memory]
  D --> L[Request limit per address]
  L --> C[Checks in a fixed order]
  C --> H[(Hash-chained ledger)]
  R[Reviewer: approve or refuse] --> H
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file, no build step |
| Data | Python objects in memory, no database |
| Fingerprint and ledger | `hmac` and `hashlib` from the standard library |
| Tests | pytest with the FastAPI test client, `ruff` for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/petition-integrity-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn desk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Order of checks:** request limit, age on 7 November 2028, citizenship, state, duplicate, takeover, outage, identity score too low (refused), typing speed, disposable email, shared device, identity score not confident (held).
- **Identity check:** simulated. Signatures typed in the page get a fixed good score and share one made-up network address. Launch night brings its own.
- **Privacy:** names, birth dates, street addresses and emails are not stored or put in the ledger. Fingerprints, device codes and network addresses stay in memory until you press **Start over**, your desk is dropped or the server restarts.
- **Visitors:** a cookie gives each visitor a separate desk. The server keeps the 200 most recent, and signing stops when a desk holds 1,500 entries, though reviews can add entries past that. A restart clears them.
- **Reviews:** a decision adds an entry and leaves the old one as it was. After a refused review that person cannot sign again, except in the takeover case.
- **Tests:** they cover duplicates, eligibility, the attack signals, takeover, the outage, the flood, a changed record, stored details and separate visitors.
- **Not included:** a real identity service, sign-in for reviewers, a database and publishing the latest hash elsewhere.
