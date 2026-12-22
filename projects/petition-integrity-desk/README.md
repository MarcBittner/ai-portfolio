# petition-integrity-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://petition-integrity-desk-demo.tanglement.dev

![petition desk after launch night](docs/screenshot.png)

A campaign that collects signatures online has to prove that each one is from a real person, who signed once and was allowed to sign. Opponents will look for bots and fakes. This desk checks every signature, holds doubtful ones for a person to decide, and keeps a record that shows if anyone changed it afterwards. All people and data are invented.

## Try it

1. Press **Run launch night**. Genuine signers, a bot farm, duplicates, account takeovers and a flood from one address hit the petition. The four totals fill and **Why signatures were not counted** lists each cause.
2. Press **Fill sample signer**, then **Sign petition**. You get "Counted" and a receipt code. Press **Sign petition** again: it is refused as already signed.
3. Press **Check receipt** to look your signature up. Then in **Review queue** press **Approve** on the first row: **Verified signatures** goes up by one.
4. Press **Tamper with a record**, then **Verify ledger**. It names the entry that was changed. Press **Restore record** and **Verify ledger** again: it reads "Ledger intact".
5. Press **Take identity vendor offline**, change **Full name** to another name, then press **Sign petition**. It reads "Held for review" and the verified total does not move.

## Why it is built this way

- If the identity vendor is down, signatures wait. Counting them unchecked would make the whole total doubtful.
- Uniqueness uses a keyed fingerprint of name, birth date and address, so the desk can spot a second signature without storing who signed.
- A flood is refused at the door, before any paid identity check, and adds nothing to the record.
- A suspected takeover does not use up the real person's signature.

## Technical details

- Python 3.11, FastAPI, one plain HTML page that works on a phone. REST API at `/docs`.
- Checks in order: request rate, age on 7 November 2028, citizenship attestation, state, duplicate, takeover, vendor outage, identity score, form speed, disposable email, shared device.
- The ledger is a SHA-256 hash chain. A review adds a new entry and never edits an old one.
- Tests cover each refusal reason, duplicates, vendor outage, the flood limit, tamper detection, that no personal details are stored, and that visitors cannot see each other's data.
- Not included: a real identity vendor (scores are simulated), sign-in, a database. State is in memory and resets on restart. A production record would also publish the latest hash outside the system, because whoever can rewrite every entry can rebuild the chain.

```sh
docker build -t petition-integrity-desk . && docker run -p 8080:8080 petition-integrity-desk
```
