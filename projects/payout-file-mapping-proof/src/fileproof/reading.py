"""A reading says what each column means and how its values count. It is proposed here and proven elsewhere."""
import re
from collections import Counter

from . import parse

FIELDS = {"id": "Transaction number", "date": "Payout date", "currency": "Currency", "amount": "Amount", "type": "Type",
          "fee": "Fee", "status": "Status", "reference": "Order reference", "merchant": "Merchant"}
REQUIRED = ("id", "date", "currency", "amount")
NAMES = {
    "id": "vorgang vorgangsnummer transaktion transaktionsnummer transaktionsid txn_id txnid transaction_id transactionid "
          "transaction psp_reference pspreference id_transaction operation_id payment_id id",
    "date": "buchungstag settlement_date settlementdate payout_date auszahlungsdatum valuta date_reglement booking_date date datum",
    "currency": "whg waehrung währung currency ccy devise moneda currency_code",
    "amount": "betrag bruttobetrag gross_amount gross amount montant importe amount_minor value brutto",
    "type": "art typ type transaction_type operation record_type tipo",
    "fee": "gebuehr gebühr gebuehren fee fees commission frais disagio merchant_fee",
    "status": "status state zustand statut estado",
    "reference": "referenz bestellnummer reference ref order_ref order_id order_reference merchant_reference",
    "merchant": "haendler händler merchant merchant_name shop store merchant_id marchand",
}
OUT = "refund|gutschrift|erstattung|chargeback|rueckbelastung|rückbelastung|storno|reversal|remboursement|devolucion"
IN = "sale|zahlung|payment|capture|purchase|kauf|vente"
NOT = r"unpaid|unsettled|\bnot\b|nicht|declin|abgelehnt|refused|failed|fehlgeschlagen|pending|offen|cancel|void|expired|rejected|error"
YES = "settled|abgerechnet|paid|success|completed|captured|ok|booked|gebucht|approved|cleared"
LONGEST_WORD = 200
CHOICES = {"unit": ("major", "hundredth", "iso"), "sign": ("written", "type"), "fee": ("ignore", "subtract", "add"),
           "rows": ("all", "settled"), "repeats": ("keep", "reference")}
WORDS = {
    "unit": {"major": "Amounts are whole money, like 12.50", "hundredth": "Amounts are hundredths, for yen too",
             "iso": "Amounts are smallest units: cents, yen"},
    "sign": {"written": "The sign in front of the amount decides", "type": "The type says if money comes in or out"},
    "fee": {"ignore": "Fees are not in the payout", "subtract": "Fees are taken off the payout", "add": "Fees are added as written"},
    "rows": {"all": "Rows of each status count", "settled": "Only settled rows count"},
    "repeats": {"keep": "Each transaction number counts", "reference": "Only the first row of an order reference counts"},
    "decimal": {",": "Decimal comma", ".": "Decimal point"},
    "date_order": {"ymd": "Year, month, day", "dmy": "Day, month, year", "mdy": "Month, day, year"},
}


def _key(name: str) -> str:
    return re.sub(r"[^\w]+", "_", re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name)).strip("_").lower()


def _guess(value: str, first: str, second: str, a: str, b: str) -> str:
    v = value.lower()
    return a if re.search(first, v) else b if re.search(second, v) else "?"


def fits(field: str, cells: list[str]) -> bool:
    """Whether the cells of a column can be what the field says."""
    if field == "amount" or field == "fee":
        filled = [c for c in cells if c] if field == "fee" else cells
        return any(all(parse.number(c, m) is not None for c in filled) for m in ",.")
    if field == "currency":
        return all(c.upper() in parse.EXPONENT for c in cells)
    if field == "date":
        return any(all(parse.day(c, o) for c in cells) for o in ("ymd", "dmy", "mdy"))
    if field == "id":
        return all(cells) and len(set(cells)) >= 0.5 * len(cells)
    if field in ("type", "status"):
        return len(set(cells)) <= 20 and max(map(len, cells)) <= LONGEST_WORD
    return True


def columns(table: dict, keep: dict | None = None) -> dict[str, str]:
    """Columns by name, checked against their cells; then by cells alone for currency and date."""
    header, out = table["header"], dict(keep or {})
    cells = {h: [r[i] for r in table["rows"]] for i, h in enumerate(header)}
    free = [h for h in header if h not in out.values()]
    for field, names in NAMES.items():
        if field in out:
            continue
        ranked = {n: i for i, n in enumerate(names.split())}
        hits = sorted((ranked[_key(h)], h) for h in free if _key(h) in ranked and fits(field, cells[h]))
        if hits:
            out[field] = hits[0][1]
            free.remove(hits[0][1])
    for field in ("currency", "date"):
        found = [h for h in free if field not in out and fits(field, cells[h])]
        if len(found) == 1:
            out[field] = found[0]
            free.remove(found[0])
    return out


def values(table: dict, cols: dict, field: str) -> list[str]:
    if field not in cols:
        return []
    at = table["header"].index(cols[field])
    return [v for v, _ in Counter(r[at] for r in table["rows"]).most_common(50)]


def vocabulary(table: dict, cols: dict, old: dict | None = None) -> dict:
    old = old or {"types": {}, "statuses": {}}
    for field in ("type", "status"):
        if any(len(v) > LONGEST_WORD for v in values(table, cols, field)):
            raise ValueError(f"The texts in {cols[field]} are too long for a {field}. Choose another column.")
    return {"types": {v: old["types"].get(v) or _guess(v, OUT, IN, "out", "in") for v in values(table, cols, "type")},
            "statuses": {v: old["statuses"].get(v) or _guess(v, NOT, YES, "not", "settled") for v in values(table, cols, "status")}}


def unexplained(r: dict) -> list[str]:
    """Words in the type and status columns that nobody has given a meaning."""
    return [v or "(empty)" for group in ("types", "statuses") for v, meaning in r[group].items() if meaning == "?"]


def marks(table: dict, cols: dict) -> list[str]:
    cells = [r[table["header"].index(cols[f])] for f in ("amount", "fee") if f in cols for r in table["rows"]]
    cells = [c for c in cells if c]
    fit = [m for m in (",", ".") if all(parse.number(c, m) is not None for c in cells)]
    if len(fit) == 2:
        fit.sort(key=lambda m: not any(m in c for c in cells))
    return fit or [",", "."]


def orders(table: dict, cols: dict) -> list[str]:
    cells = {r[table["header"].index(cols["date"])] for r in table["rows"]} if "date" in cols else set()
    return [o for o in ("ymd", "dmy", "mdy") if all(parse.day(c, o) for c in cells)] or ["ymd", "dmy", "mdy"]


def propose(table: dict, cols: dict | None = None) -> dict:
    """The literal reading: amounts as written, each row counts, fees ignored."""
    cols = columns(table, cols)
    return {"columns": cols, "decimal": marks(table, cols)[0], "date_order": orders(table, cols)[0], "unit": "major",
            "sign": "written", "fee": "ignore", "rows": "all", "repeats": "keep", "confirmed": False,
            **vocabulary(table, cols)}


def carry(old: dict, table: dict) -> dict:
    """Yesterday's reading for today's file. Columns that are gone are looked for again."""
    cols = columns(table, {f: c for f, c in old["columns"].items() if c in table["header"]})
    return {**old, "columns": cols, "confirmed": False, **vocabulary(table, cols, old)}


def describe(r: dict) -> list[str]:
    return [WORDS[k][r[k]] for k in ("unit", "sign", "fee", "rows", "repeats", "decimal", "date_order")]


def _style(table: dict, r: dict) -> str:
    col = r["columns"].get("amount")
    if col not in table["header"]:
        return ""
    cells = [x[table["header"].index(col)] for x in table["rows"]]
    return "whole numbers" if all(re.fullmatch(r"[-+(]?\d+[-)]?", c) for c in cells) else "numbers with decimals"


def changes(old_table: dict, old: dict, table: dict, new: dict) -> list[str]:
    out = []
    gone = [h for h in old_table["header"] if h not in table["header"]]
    came = [h for h in table["header"] if h not in old_table["header"]]
    if gone:
        out.append(f"Column gone: {', '.join(gone)}.")
    if came:
        out.append(f"New column: {', '.join(came)}.")
    a, b = _style(old_table, old), _style(table, new)
    if a and b and a != b:
        out.append(f"Amounts were {a}, now they are {b}.")
    for field, name in (("type", "type"), ("status", "status"), ("currency", "currency")):
        fresh = [v for v in values(table, new["columns"], field) if v not in values(old_table, old["columns"], field)]
        if fresh:
            out.append(f"New {name}: {', '.join(fresh[:5])}.")
    out += [f'Rule changed: "{WORDS[k][new[k]]}". Last file: "{WORDS[k][old[k]]}".' for k in WORDS if new[k] != old[k]]
    return out


def apply(table: dict, r: dict, stop_early: bool = False) -> tuple[list[dict], list[str]]:
    """Each row with the money it moves, and the reasons a row cannot be read."""
    at = {f: table["header"].index(c) for f, c in r["columns"].items()}
    get = lambda row, f: row[at[f]] if f in at else ""  # noqa: E731
    out, problems, ids, refs = [], [], {}, set()
    for n, row in enumerate(table["rows"], 2):
        if stop_early and problems:
            break
        ccy, i = get(row, "currency").upper(), get(row, "id")
        what, kind, state = "", get(row, "type"), get(row, "status")
        when, value = parse.day(get(row, "date"), r["date_order"]), parse.number(get(row, "amount"), r["decimal"])
        amount = parse.to_minor(value, r["unit"], ccy)
        fee_text = get(row, "fee")
        fee = 0
        if r["fee"] != "ignore" and fee_text:
            fee = parse.to_minor(parse.number(fee_text, r["decimal"]), r["unit"], ccy)
        if not i:
            what = "has no transaction number"
        elif ccy not in parse.EXPONENT:
            what = f'has the currency "{ccy[:10]}", which this tool does not know'
        elif when is None:
            what = f'has the date "{get(row, "date")[:20]}", which does not fit "{WORDS["date_order"][r["date_order"]].lower()}"'
        elif value is None:
            what = f'has the amount "{get(row, "amount")[:24]}", which is no number with a {WORDS["decimal"][r["decimal"]].lower()}'
        elif amount is None or fee is None:
            part = get(row, "amount") if amount is None else fee_text
            what = f'has "{part[:24]}" {ccy}, which is not a whole number of the smallest {ccy} unit in this reading'
        elif r["sign"] == "type" and r["types"].get(kind, "?") == "?":
            what = f'has the type "{kind[:30]}". Say if money comes in or goes out'
        elif r["rows"] == "settled" and r["statuses"].get(state, "?") == "?":
            what = f'has the status "{state[:30]}". Say if it counts as settled'
        if what:
            problems.append(f"Line {n} {what}.")
            continue
        net = amount if r["sign"] == "written" else -abs(amount) if r["types"][kind] == "out" else amount
        net += {"ignore": 0, "subtract": -fee, "add": fee}[r["fee"]]
        x = {"line": n, "id": i, "reference": get(row, "reference"), "day": when, "currency": ccy, "net": net,
             "merchant": get(row, "merchant"), "type": kind, "status": state, "left_out": ""}
        if i in ids:
            if ids[i][1] != row:
                problems.append(f"Line {n} repeats transaction number {i[:40]} of line {ids[i][0]} with other content.")
                continue
            x["left_out"] = "exact repeat of an earlier line"
        elif r["rows"] == "settled" and r["statuses"][state] == "not":
            x["left_out"] = f'status "{state}" is not settled'
        elif r["repeats"] == "reference" and x["reference"] and x["reference"] in refs:
            x["left_out"] = "order reference seen before"
        if not x["left_out"] and x["reference"]:
            refs.add(x["reference"])
        ids.setdefault(i, (n, row))
        out.append(x)
    return out, problems
