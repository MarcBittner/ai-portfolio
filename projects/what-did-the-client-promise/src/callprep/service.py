"""One press of the button: read this client from the database, check, and say where things stand."""

from datetime import datetime
from zoneinfo import ZoneInfo

from callprep import corpus, db, pipeline, status, sync

CLIENT = "dana"
ZONE = corpus.CLIENTS[CLIENT]["time_zone"]
NOW = datetime(2027, 1, 4, 9, 40, tzinfo=ZoneInfo(ZONE))
SHOWN = 5
AROUND = 2


def _prepare_client(cur, answer, next_batch):
    """The visitor's two changes, made inside the transaction that will be rolled back."""
    client = corpus.CLIENTS[CLIENT]
    if answer != "heard":
        choice = client["choice"]
        cur.execute(db.sql("change_answer"), [choice["answers"][answer], choice["call_id"], choice["turn"]])
    if next_batch:
        sync.load_batch(cur, CLIENT, sync.read_batch(client["next_batch"]))


def _calls(cur):
    turns = cur.execute(db.sql("read_turns")).fetchall()
    calls = []
    for call in cur.execute(db.sql("read_calls")).fetchall():
        own = [t for t in turns if t["call_id"] == call["call_id"]]
        calls.append({"call_id": call["call_id"], "date": call["held_on"].isoformat(), "turns": own})
    return calls


def _minute(start_ms):
    return f"{start_ms // 60000}:{start_ms // 1000 % 60:02d}"


def _store_proofs(cur, calls, entry):
    """Write each proof as a text quote. The foreign key refuses one that points anywhere else."""
    texts = {(c["call_id"], t["turn_no"]): t["text"] for c in calls for t in c["turns"]}
    for proof in entry["proofs"]:
        text = texts[proof["call_id"], proof["turn_no"]]
        exact = proof["exact"]
        at = text.index(exact)
        cur.execute(
            db.sql("add_proof"),
            [CLIENT, proof["call_id"], proof["turn_no"], exact, text[max(0, at - 32) : at],
             text[at + len(exact) : at + len(exact) + 32]],
        )
        proof["minute"] = _minute(proof["start_ms"])
        proof["said_on"] = status.day(proof["call_date"])


def prepare(answer, next_batch):
    client = corpus.CLIENTS[CLIENT]
    with db.for_client(CLIENT) as cur:
        _prepare_client(cur, answer, next_batch)
        calls = _calls(cur)
        rows = cur.execute(db.sql("read_rows")).fetchall()
        covered = cur.execute(db.sql("read_cover")).fetchone()["covered_until"]
        result = pipeline.read_calls(client["name"], client["first_name"], calls)
        for record in result["promises"]:
            for entry in record["history"]:
                _store_proofs(cur, calls, entry)
            record["proofs"] = [p for entry in record["history"] for p in entry["proofs"]]
            status.place(record, rows, covered, ZONE, NOW)
        for entry in result["ask_her"] + [x for x in result["left_out"] if x["quote_stands"]]:
            _store_proofs(cur, calls, entry)
    promises = status.order(result["promises"])
    return {
        "opening": status.opening(client["first_name"], promises),
        "promises": promises[:SHOWN],
        "more": max(0, len(promises) - SHOWN),
        "ask_her": result["ask_her"],
        "left_out": result["left_out"],
        "covered_until": status.clock(covered.astimezone(ZoneInfo(ZONE))),
        "batch_loaded": next_batch,
        "read": {
            "clients": [client["name"]],
            "turns": sum(len(c["turns"]) for c in calls),
            "rows": len(rows),
            "sql": [db.sql(n).strip() for n in ("set_client", "read_calls", "read_turns", "read_rows", "read_cover")],
        },
    }


def transcript(call_id, turn_no, answer):
    """The asked turn with the two turns before and after it, or None."""
    with db.for_client(CLIENT) as cur:
        _prepare_client(cur, answer, False)
        call = next((c for c in _calls(cur) if c["call_id"] == call_id), None)
    if not call or not any(t["turn_no"] == turn_no for t in call["turns"]):
        return None
    return {
        "date": status.day(call["date"], weekday=True),
        "turns": [
            {"turn_no": t["turn_no"], "speaker": t["speaker"], "text": t["text"], "minute": _minute(t["start_ms"]),
             "marked": t["turn_no"] == turn_no}
            for t in call["turns"]
            if abs(t["turn_no"] - turn_no) <= AROUND
        ],
    }
