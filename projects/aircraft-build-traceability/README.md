# aircraft-build-traceability

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://aircraft-build-traceability-demo.tanglement.dev

![build record of a battery module held by a nonconformance](docs/screenshot.png)

A team that builds battery modules for electric aircraft has to know whether each unit may ship, and has to prove later what went into it. This demo keeps the as-built record: which part lots are inside, what was measured, who signed, and what went wrong. It holds a unit until every record is complete. All data is invented.

## Try it

1. Press **Reset sample data**. Module **BM-0103** is open: a torque of 11.2 Nm is outside 8.5 to 9.5, so **NCR-1** (a nonconformance report) holds step 2. Press **Draft write-up with AI** for a description that code has checked against the record.
2. Press **BM-0104**, type `TB-5541` in **Scan lot number** and press **Install part**. It is refused because the lot has no certificate.
3. Open **Supplier feed** and press **Receive next message** four times. You see a timeout waiting to be retried, an old version ignored and a junk message set aside. The resent message adds no row. Press **Retry failed**, go back to **Build records**, and install `TB-5541` on BM-0104. It is now accepted.
4. Set **Signing as** to **QA-03 (inspector)**. Open **Trace a lot**, keep lot **CG-7731**, and see the three modules that contain it. Press **Quarantine lot**. The module already released now reads **Released, needs action**.
5. Open **Record history** and press **Verify history**. Then press **Simulate a database edit** and verify again: it names the altered record.

## Why it is built this way

- Release is calculated from the records, never typed in. A missing part, an unsigned step, an open NCR, a bad lot or a superseded revision each block it.
- History is append-only and chained: each record carries a fingerprint of the one before, so an edit made around the application still shows. Refused actions are recorded too.
- The supplier system is treated as unreliable. Each message is stored once by its id, older versions cannot overwrite newer ones, retries stop after three tries, and a feed can never lift a quarantine.
- A language model may word an NCR, but code rejects a draft that drops a number or proposes what to do with the part. That decision belongs to the inspector.

## Technical details

- Python 3.11 and FastAPI (`/docs`), SQLite with foreign keys, one transaction per action so a change and its history record are saved together.
- React 18 and TypeScript, built with Vite. One Docker image.
- **Download as-built record** on a module gives its parts, steps, NCRs, history and a chain check as JSON.
- Tests: pytest covers the release gate, refusals, the feed, lot tracing, tamper detection and the draft check. Vitest covers the screen logic.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or if it fails, a plain template is used and the screen says so.
- Data resets on restart and visitors share it.
- Not included: sign-in (the badge picker stands in for it), a real supplier connection, electronic signatures that would satisfy a regulator, and anchoring the latest fingerprint outside the database. Someone able to rewrite the whole chain could hide an edit without that anchor.

```sh
docker build -t aircraft-build-traceability . && docker run -p 8080:8080 aircraft-build-traceability
```
