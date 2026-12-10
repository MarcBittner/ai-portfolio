# demurrage-invoice-auditor

Is this freight invoice right? Shippers are billed demurrage when a container sits at the terminal too long and detention when the empty box comes back late. This app checks one carrier invoice, line by line and day by day, against two event feeds, and shows the rule behind every disputed dollar.

1. **Audit.** Eleven invoice lines, $10,890 billed. $3,640 is disputed, with the rule that fired: billed during free time, during a customs hold, on a day the terminal was closed, when no return appointment existed, after the container had left, above the tariff rate, billed twice, or invoiced too late.
2. **Feeds that disagree.** A terminal feed and a carrier feed use different codes. Repeats are dropped, unknown codes are listed, and when the two give different pickup dates that change the amount, the line goes to a person instead of being disputed.
3. **A notice in plain text.** "No empty return appointments were available on November 11 and 12." The model turns it into a dated exception, code accepts it only if those dates are written in the notice, a person applies it, and the disputed amount moves to $4,240.
4. **Dispute.** The model writes the opening. Code rejects any amount or container it did not compute. Nothing is sent without a named person.

Everything is fictional and bundled in the app. Nothing real is read or sent.

**Live:** https://demurrage-invoice-auditor.demo.tanglement.ai (model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. **Audit invoice**, then click line L3 (customs hold), L2 (free time) and L9 (feeds disagree).
2. **Read the notice**, then **Apply and re-audit**: two more days are excused on L6, and the free time on L7 moves two days later.
3. Pick **Vague advisory** and read it: nothing to apply.
4. **Draft the dispute**, **Try sending with no approver** (refused), then **Approve and send**.
5. **Run the eval** and **Show the log**.

## Why it is built this way

An audit that moves money has to be explainable to the carrier who receives the dispute. So the rules are plain code that can be read and tested, and the model is used only where the input is free text or the output is prose, with a check on both.

## Run locally

```bash
cd projects/demurrage-invoice-auditor
./run.sh setup
./run.sh eval        # offline, prints the eval table, exit code is the gate
./run.sh serve       # http://127.0.0.1:8091
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for model-written text; without it the same places use date rules and a template, and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, no database, 256 MB; state is in memory, one desk per `x-session` header (50 kept).
- **Ingestion (`feeds.py`):** both feeds are mapped to (container, event, date). Exact repeats are counted and dropped; unmapped codes are reported; two different dates for the same pickup, availability or return are a conflict.
- **Rules (`rules.py`):** free time starts the day after availability (demurrage, working days) or pickup (detention, calendar days). Customs holds, terminal closures and (for detention) days with no return appointment neither use free time nor get charged. Duplicate and late-invoice lines are disputed whole (30-day window). A conflict that changes the amount, or a missing start or end event, is sent to review.
- **Tariff:** a made-up one in `data.py`. Real tariffs differ by carrier, terminal and contract.
- **Model boundary (`ai.py`):** a proposed exception must be the one allowed type, with real dates that appear in the notice, at most 14 days. A letter may state only computed amounts and disputed containers, and must state the total. A rejected reply falls back to date rules or a template.
- **Send gate and log (`desk.py`):** named approver, checked draft, one send, simulated; SHA-256 hash chain.
- **Eval (`evaluate.py`, `truth.py`):** 16 invoice lines and 4 notices labelled by hand in `truth.py`, which the rules never import; reported per rule. It is a regression gate on synthetic data, not a measure of accuracy on real invoices.
- **On AWS:** each piece maps to a managed one (feed drops to S3, ingestion on a queue with a worker per source, events in Postgres). This demo runs as a single container and does not use AWS.
