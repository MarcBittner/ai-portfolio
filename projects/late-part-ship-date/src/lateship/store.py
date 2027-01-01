"""One store for what engineering, purchasing, the shop floor and testing know, one copy per visitor."""

import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import date

from . import days, reading, rules

DATA = reading.DATA
LATE = (2, 5, 10)
BY = "Order lead (you)"
MAX_COPIES = 300
WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight"]
OF_COPY = "copy_id TEXT NOT NULL REFERENCES copies(id) ON DELETE CASCADE"

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS copies (id TEXT PRIMARY KEY, version INTEGER, late INTEGER, created REAL, seen REAL);
CREATE TABLE IF NOT EXISTS shop ({OF_COPY} UNIQUE, part TEXT, drawing TEXT, benches INTEGER,
  assembly_days INTEGER, test_days INTEGER, promised_day INTEGER, told_day INTEGER, motor_cost INTEGER);
CREATE TABLE IF NOT EXISTS robots ({OF_COPY}, no INTEGER, drawing TEXT, motor_serial TEXT, step TEXT,
  test_result TEXT, PRIMARY KEY (copy_id, no));
CREATE TABLE IF NOT EXISTS plan ({OF_COPY}, robot INTEGER, bench INTEGER, start_day INTEGER, test_day INTEGER,
  PRIMARY KEY (copy_id, robot), FOREIGN KEY (copy_id, robot) REFERENCES robots(copy_id, no) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS orders ({OF_COPY}, no TEXT, supplier TEXT, pieces INTEGER, unit_price INTEGER,
  due_day INTEGER, new_day INTEGER, air_pieces INTEGER DEFAULT 0, air_day INTEGER, status TEXT,
  PRIMARY KEY (copy_id, no));
CREATE TABLE IF NOT EXISTS quotes ({OF_COPY}, key TEXT, maker TEXT, source TEXT, drawing TEXT, pieces INTEGER,
  day INTEGER, price INTEGER, valid_until INTEGER, new_maker INTEGER, PRIMARY KEY (copy_id, key));
CREATE TABLE IF NOT EXISTS proposals (id TEXT PRIMARY KEY, {OF_COPY}, version INTEGER, late INTEGER, body TEXT);
CREATE TABLE IF NOT EXISTS decisions ({OF_COPY} UNIQUE, proposal_id TEXT REFERENCES proposals(id), body TEXT);
"""


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


@contextmanager
def connect(path):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        yield db
    finally:
        db.close()


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")


def init(path):
    with connect(path) as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(SCHEMA)


def text_of(name):
    return (DATA / "texts" / f"{name}.txt").read_text()


def copy_row(db, copy_id):
    return db.execute("SELECT * FROM copies WHERE id = ?", (copy_id,)).fetchone()


def new_copy(db, copy_id, version=1):
    now = time.time()
    with transaction(db):
        db.execute("DELETE FROM copies WHERE id = ?", (copy_id,))
        db.execute("DELETE FROM copies WHERE id IN (SELECT id FROM copies ORDER BY seen DESC LIMIT -1 OFFSET ?)",
                   (MAX_COPIES - 1,))
        db.execute("INSERT INTO copies VALUES (?, ?, 5, ?, ?)", (copy_id, version, now, now))
        db.execute("INSERT INTO shop VALUES (?, 'motor set', 'C', 2, 2, 1, 15, 15, ?)", (copy_id, 5 * 640))
        for no in range(1, 9):
            have = no <= 3
            db.execute("INSERT INTO robots VALUES (?, ?, 'C', ?, ?, 'not tested yet')",
                       (copy_id, no, f"MT-{4200 + no}" if have else None,
                        "motor set here, ready for a bench" if have else "waiting for its motor set"))
        db.execute("INSERT INTO orders (copy_id, no, supplier, pieces, unit_price, due_day, new_day, status) "
                   "VALUES (?, 'PO-118', 'the motor supplier', 5, 640, 5, 5, 'open')", (copy_id,))
        _write_slots(db, copy_id, rules.planner.plan([0] * 3 + [5] * 5, [0, 0]))
        readings = {name: reading.recorded()[name] for name in ("quote-k", "quote-l", "quote-m")}
        for name, saved in readings.items():
            offers, _ = reading.check(saved["answer"], text_of(name))
            _store_offer(db, copy_id, name, offers[0])
        _store_mail(db, copy_id, 5, reading.check(reading.recorded()["mail-5"]["answer"], text_of("mail-5"))[0])


def _day(iso):
    return None if iso is None else days.to_number(date.fromisoformat(iso))


def _store_offer(db, copy_id, name, offer):
    key = name[-1].upper()
    db.execute("INSERT OR REPLACE INTO quotes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
               (copy_id, key, f"maker {key}", name, offer["drawing"], offer["pieces"], offer["lead_days"],
                offer["price"], _day(offer["valid_until"])))


def _store_mail(db, copy_id, late, offers):
    by_kind = {o["kind"]: o for o in offers}
    db.execute("UPDATE orders SET new_day = ? WHERE copy_id = ? AND no = 'PO-118'",
               (_day(by_kind["new_date"]["date"]), copy_id))
    air = by_kind["air"]
    db.execute("INSERT OR REPLACE INTO quotes VALUES (?, 'air', 'the motor supplier', ?, ?, ?, ?, ?, ?, 0)",
               (copy_id, f"mail-{late}", air["drawing"], air["pieces"], _day(air["date"]), air["price"],
                _day(air["valid_until"])))


def set_mail(db, copy_id, late):
    with transaction(db):
        if db.execute("SELECT 1 FROM decisions WHERE copy_id = ?", (copy_id,)).fetchone():
            raise Refused(409, "Already decided. Press Start over to try another mail.")
        if copy_row(db, copy_id)["late"] == late:
            return
        name = f"mail-{late}"
        offers, _ = reading.check(reading.recorded()[name]["answer"], text_of(name))
        _store_mail(db, copy_id, late, offers)
        db.execute("UPDATE copies SET late = ?, version = version + 1 WHERE id = ?", (late, copy_id))


def reset(db, copy_id):
    new_copy(db, copy_id, copy_row(db, copy_id)["version"] + 1)


def case_of(db, copy_id):
    """What the four departments know, in the shape the rules take (the 60 mornings have the same)."""
    shop = db.execute("SELECT * FROM shop WHERE copy_id = ?", (copy_id,)).fetchone()
    robots = db.execute("SELECT * FROM robots WHERE copy_id = ? ORDER BY no", (copy_id,)).fetchall()
    po = db.execute("SELECT * FROM orders WHERE copy_id = ? AND no = 'PO-118'", (copy_id,)).fetchone()
    offers = []
    for q in db.execute("SELECT * FROM quotes WHERE copy_id = ? ORDER BY key != 'air', key", (copy_id,)):
        offer = {"key": q["key"], "kind": "air" if q["key"] == "air" else "maker", "drawing": q["drawing"],
                 "pieces": q["pieces"], "day": q["day"], "valid_until": q["valid_until"],
                 "new_maker": bool(q["new_maker"]), "maker": q["maker"]}
        offer["extra_per_piece" if q["key"] == "air" else "unit_price"] = q["price"]
        offers.append(offer)
    return {"robots": len(robots), "motors_in": sum(r["motor_serial"] is not None for r in robots),
            "drawing": shop["drawing"], "assembly_days": shop["assembly_days"], "test_days": shop["test_days"],
            "bench_free_from": [0] * shop["benches"], "stand_closed": [], "planned_supply_day": po["due_day"],
            "late_days": po["new_day"] - po["due_day"], "promised_day": shop["promised_day"],
            "po_unit_price": po["unit_price"], "offers": offers}


def plural(count, word):
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def read_as(field, value):
    if field in ("date", "valid_until"):
        return days.show(_day(value))
    if field == "lead_days":
        return plural(value, "working day")
    return f"${value:,}" if field == "price" else str(value)


def offer_label(case, key):
    missing = case["robots"] - case["motors_in"]
    if key == "wait":
        return "Wait for the supplier"
    if key == "air":
        flown = next(o for o in case["offers"] if o["key"] == "air")["pieces"]
        return f"{WORDS[flown].capitalize()} motor sets by air, {WORDS[missing - flown]} later"
    return f"Another maker: maker {key}"


def build(case):
    """Everything a proposal shows, worked out from the case."""
    result = rules.evaluate(case)
    missing = case["robots"] - case["motors_in"]
    supplier = case["planned_supply_day"] + case["late_days"]
    promised = case["promised_day"]
    by_key = {o["key"]: o for o in case["offers"]}
    rows, not_offered = [], []
    for key, figures in result["offers"].items():
        offer = by_key.get(key)
        if not figures["usable"]:
            not_offered.append(f"Not offered: {figures['why']}. ({offer['maker']})")
            continue
        late_by = figures["ready"] - promised
        keeps = late_by <= 0
        note = None
        if key == "wait":
            usable = days.show(supplier)
        elif key == "air":
            flown = min(offer["pieces"], missing)
            usable = f"{flown} on {days.show(min(offer['day'], supplier))}, {missing - flown} on {days.show(supplier)}"
        else:
            usable_day = offer["day"] + rules.MEASURE_DAYS
            usable = days.show(usable_day)
            note = (f"Quoted {offer['day']} working days. Usable after {usable_day}, because the first piece "
                    "from a new maker is measured first.")
            if not keeps:
                note += f" Misses the date by {plural(late_by, 'working day')}."
        rows.append({"key": key, "label": offer_label(case, key), "cost": f"+${figures['extra']:,}",
                     "usable": usable, "ready": days.show(figures["ready"]), "keeps": keeps,
                     "verdict": "Keeps the date" if keeps else f"Misses the date by {plural(late_by, 'working day')}",
                     "note": note, "chosen": key == result["right"]})
    choice = result["right"]
    cost = result["offers"][choice]["extra"]
    stop = f"{WORDS[missing].capitalize()} of {WORDS[case['robots']]} robots stop."
    action = {"wait": "waiting for the supplier, at no extra cost,",
              "air": f"{WORDS[by_key['air']['pieces']]} motor sets by air for ${cost:,}"}.get(
        choice, f"{WORDS[missing]} motor sets from another maker (maker {choice}) for ${cost:,} more")
    if result["keeps"]:
        sentence = f"{stop} Say yes to {action} and all {WORDS[case['robots']]} still ship on the promised day."
    else:
        sentence = (f"{stop} No offer keeps the promised day. The earliest true day is "
                    f"{days.show(result['ready'])}: say yes to {action.rstrip(',')} and tell the customer.")
    return {"sentence": sentence, "choice": choice, "rows": rows, "not_offered": not_offered}


def propose(db, copy_id):
    copy = copy_row(db, copy_id)
    if db.execute("SELECT 1 FROM decisions WHERE copy_id = ?", (copy_id,)).fetchone():
        raise Refused(409, "Already decided. Press Start over to see the proposal again.")
    names = [f"mail-{copy['late']}", "quote-k", "quote-l", "quote-m"]
    # Reading can take seconds with a live model, so it happens before the transaction.
    read = {name: reading.read(name, text_of(name)) for name in names}
    # The page names one source, so a live reading counts only when every message got one.
    if any(r["source"] != "live" for r in read.values()):
        read = {name: reading.read(name, text_of(name), live=False) for name in names}
    with transaction(db):
        copy = copy_row(db, copy_id)
        if names[0] != f"mail-{copy['late']}":
            raise Refused(409, "Another mail arrived while this one was read. Press the button again.")
        for name, result in read.items():
            if name.startswith("mail"):
                _store_mail(db, copy_id, copy["late"], result["offers"])
            else:
                _store_offer(db, copy_id, name, result["offers"][0])
        body = build(case_of(db, copy_id))
        body["id"] = secrets.token_urlsafe(12)
        body["version"] = copy["version"]
        body["source"] = "live" if all(r["source"] == "live" for r in read.values()) else "recorded"
        body["reading"] = [
            {"from": name, "fields": [{"name": reading.NAMES[f], "value": read_as(f, o[f]), "words": w}
                                      for o in r["offers"] for f, w in o["words"].items()],
             "questions": r["questions"]} for name, r in read.items()]
        db.execute("INSERT INTO proposals VALUES (?, ?, ?, ?, ?)",
                   (body["id"], copy_id, copy["version"], copy["late"], json.dumps(body)))
        db.execute("DELETE FROM proposals WHERE copy_id = ? AND id NOT IN "
                   "(SELECT id FROM proposals WHERE copy_id = ? ORDER BY rowid DESC LIMIT 20)", (copy_id, copy_id))
    return body


def _write_slots(db, copy_id, slots):
    db.execute("DELETE FROM plan WHERE copy_id = ?", (copy_id,))
    for robot, slot in enumerate(slots, 1):
        db.execute("INSERT INTO plan VALUES (?, ?, ?, ?, ?)",
                   (copy_id, robot, slot.bench + 1, slot.start, slot.test_day))


def plan_ready(db, copy_id):
    return db.execute("SELECT max(test_day) + 1 FROM plan WHERE copy_id = ?", (copy_id,)).fetchone()[0]


def write_purchase_order(db, copy_id, case, choice):
    po = db.execute("SELECT * FROM orders WHERE copy_id = ? AND no = 'PO-118'", (copy_id,)).fetchone()
    old = f"PO-118: {po['pieces']} motor sets from the motor supplier, due {days.show(po['due_day'])}"
    offer = next((o for o in case["offers"] if o["key"] == choice), None)
    if choice == "wait":
        db.execute("UPDATE orders SET due_day = new_day WHERE copy_id = ? AND no = 'PO-118'", (copy_id,))
        new = f"PO-118: {po['pieces']} motor sets, now due {days.show(po['new_day'])}"
        goes_out = f"To the motor supplier: we accept {days.show(po['new_day'])} for the motor sets."
    elif choice == "air":
        flown, rest = offer["pieces"], po["pieces"] - offer["pieces"]
        db.execute("UPDATE orders SET due_day = new_day, air_pieces = ?, air_day = ? WHERE copy_id = ? AND no = "
                   "'PO-118'", (flown, offer["day"], copy_id))
        new = f"PO-118: {flown} by air on {days.show(offer['day'])}, {rest} due {days.show(po['new_day'])}"
        goes_out = (f"To the motor supplier: please fly {flown} motor sets for {days.show(offer['day'])} and send "
                    f"the other {rest} on {days.show(po['new_day'])}. Air freight "
                    f"${rules.extra_cost(case, offer):,}.")
    else:
        db.execute("UPDATE orders SET status = 'cancelled' WHERE copy_id = ? AND no = 'PO-118'", (copy_id,))
        db.execute("INSERT INTO orders (copy_id, no, supplier, pieces, unit_price, due_day, new_day, status) "
                   "VALUES (?, 'PO-119', ?, ?, ?, ?, ?, 'open')",
                   (copy_id, offer["maker"], po["pieces"], offer["unit_price"], offer["day"], offer["day"]))
        new = (f"PO-118 cancelled. PO-119: {po['pieces']} motor sets from {offer['maker']}, "
               f"due {days.show(offer['day'])}")
        goes_out = (f"To {offer['maker']}: please supply {po['pieces']} motor sets, drawing {case['drawing']}, "
                    f"${offer['unit_price']:,} each. To the motor supplier: please cancel PO-118.")
    return {"what": "Purchase order", "old": old, "new": new}, goes_out


def write_plan(db, copy_id, case, choice):
    old_ready = plan_ready(db, copy_id)
    query = "SELECT test_day + 1 FROM plan WHERE copy_id = ? ORDER BY robot"
    before = [r[0] for r in db.execute(query, (copy_id,))]
    offer = next((o for o in case["offers"] if o["key"] == choice), None)
    _write_slots(db, copy_id, rules.slots(case, offer))
    after = [r[0] for r in db.execute(query, (copy_id,))]
    robots = [{"robot": i + 1, "old": days.show(a), "new": days.show(b)}
              for i, (a, b) in enumerate(zip(before, after, strict=True))]
    change = {"what": "Plan of the shop", "old": f"Last robot ready {days.show(old_ready)}",
              "new": f"Last robot ready {days.show(plan_ready(db, copy_id))}"}
    return change, robots


def write_cost(db, copy_id, case, choice):
    old = db.execute("SELECT motor_cost FROM shop WHERE copy_id = ?", (copy_id,)).fetchone()[0]
    offer = next((o for o in case["offers"] if o["key"] == choice), None)
    new = old + rules.extra_cost(case, offer)
    db.execute("UPDATE shop SET motor_cost = ? WHERE copy_id = ?", (new, copy_id))
    return {"what": "Cost of the motor sets", "old": f"${old:,}", "new": f"${new:,}"}


def customer_line(told, promised, confirmed=False):
    if told > promised:
        late = plural(told - promised, "working day")
        return f"Your 8 robots ship on {days.show(told)}, {late} later than promised. We are sorry."
    return f"Your 8 robots ship on {days.show(told)}{', as promised' if confirmed else ''}."


def write_customer_day(db, copy_id):
    shop = db.execute("SELECT * FROM shop WHERE copy_id = ?", (copy_id,)).fetchone()
    told = max(shop["promised_day"], plan_ready(db, copy_id))
    db.execute("UPDATE shop SET told_day = ? WHERE copy_id = ?", (told, copy_id))
    return {"what": "What the customer reads", "old": customer_line(shop["told_day"], shop["promised_day"]),
            "new": customer_line(told, shop["promised_day"], confirmed=True)}


def _what_changed(db, copy, proposal, body):
    if proposal["late"] != copy["late"]:
        return (f"Another mail arrived: the motor sets are now {copy['late']} working days late, "
                f"not {proposal['late']}.")
    if proposal["version"] != copy["version"]:
        return "The order was changed or started over since you saw this proposal."
    fresh = build(case_of(db, copy["id"]))
    if any(fresh[f] != body[f] for f in ("sentence", "choice", "rows", "not_offered")):
        case = case_of(db, copy["id"])
        why = rules.evaluate(case)["offers"][body["choice"]]["why"]
        if why:
            return f"The offer you saw ({offer_label(case, body['choice'])}) no longer holds: {why}."
        return "The record changed since you saw this proposal."
    return None


def yes(db, copy_id, proposal_id, version):
    """The only way anything is ordered. All five writes happen in one transaction or none does."""
    with transaction(db):
        copy = copy_row(db, copy_id)
        done = db.execute("SELECT * FROM decisions WHERE copy_id = ?", (copy_id,)).fetchone()
        if done:
            if done["proposal_id"] == proposal_id:
                return True
            earlier = json.loads(done["body"])
            raise Refused(412, f"Someone already ordered: {earlier['label']}, {earlier['at']}.")
        proposal = db.execute("SELECT * FROM proposals WHERE id = ? AND copy_id = ?",
                              (proposal_id, copy_id)).fetchone()
        if not proposal:
            raise Refused(412, "This proposal is no longer on record. The order was started over.")
        body = json.loads(proposal["body"])
        changed = _what_changed(db, copy, proposal, body)
        if changed or version != str(proposal["version"]):
            raise Refused(412, changed or "The version you sent is not the one of this proposal.")
        case, choice = case_of(db, copy_id), body["choice"]
        known = [f"The supplier's mail: {copy['late']} working days late."] + [
            f"{r['label']}: {r['cost']}, last robot ready {r['ready']}, {r['verdict'].lower()}."
            for r in body["rows"]] + body["not_offered"] + [f"Record version {copy['version']}."]
        order_change, goes_out = write_purchase_order(db, copy_id, case, choice)
        plan_change, robots = write_plan(db, copy_id, case, choice)
        cost_change = write_cost(db, copy_id, case, choice)
        customer_change = write_customer_day(db, copy_id)
        minutes = min(int((time.time() - copy["created"]) // 60), 500)
        hour, minute = divmod(8 * 60 + 30 + minutes, 60)
        decision = {"by": BY, "at": f"{days.show(0)}, {hour:02d}:{minute:02d}", "label": offer_label(case, choice),
                    "known": known, "changes": [order_change, plan_change, cost_change, customer_change],
                    "robots": robots, "goes_out": goes_out}
        db.execute("INSERT INTO decisions VALUES (?, ?, ?)", (copy_id, proposal_id, json.dumps(decision)))
        db.execute("UPDATE copies SET version = version + 1 WHERE id = ?", (copy_id,))
    return False


def state(db, copy_id):
    copy = copy_row(db, copy_id)
    db.execute("UPDATE copies SET seen = ? WHERE id = ?", (time.time(), copy_id))
    shop = db.execute("SELECT * FROM shop WHERE copy_id = ?", (copy_id,)).fetchone()
    done = db.execute("SELECT body FROM decisions WHERE copy_id = ?", (copy_id,)).fetchone()
    robots = []
    for r in db.execute("SELECT * FROM robots JOIN plan ON plan.copy_id = robots.copy_id AND plan.robot = robots.no "
                        "WHERE robots.copy_id = ? ORDER BY no", (copy_id,)):
        robots.append({"no": r["no"], "motor": r["motor_serial"] or "not here yet", "drawing": r["drawing"],
                       "step": r["step"], "test": r["test_result"],
                       "planned": f"bench {r['bench']} from {days.show(r['start_day'])}, tested "
                                  f"{days.show(r['test_day'])}",
                       "ships": days.show(shop["told_day"])})
    return {"version": copy["version"], "late": copy["late"], "mail": text_of(f"mail-{copy['late']}"),
            "promised": days.show(shop["promised_day"]), "plan_ready": days.show(plan_ready(db, copy_id)),
            "customer": customer_line(shop["told_day"], shop["promised_day"], confirmed=bool(done)),
            "robots": robots, "decision": json.loads(done["body"]) if done else None}
