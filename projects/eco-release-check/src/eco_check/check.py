"""Compare what engineering released with what the planning system (ERP) holds."""
from . import sample

MAX_LINES = 200
CHOICES = {
    "not started": ["Move to the new revision", "Cancel and reissue"],
    "in process": ["Rework to the new revision", "Finish at the old revision under a deviation"],
    "open": ["Change the order", "Accept the old part under a deviation", "Cancel the order"],
}


class BadInput(ValueError):
    def __init__(self, field, message):
        super().__init__(f"{field}: {message}")
        self.field = field


def _rows(text, field, width):
    if not isinstance(text, str):
        raise BadInput(field, "send text, one line per row")
    lines = [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if line.strip()]
    if not lines:
        raise BadInput(field, "it is empty; add at least one line")
    if len(lines) > MAX_LINES:
        raise BadInput(field, f"more than {MAX_LINES} lines")
    out = {}
    for n, line in lines:
        cells = [c.strip() for c in line.split(",")]
        if len(cells) != width or not all(cells):
            raise BadInput(field, f"line {n} needs {width} values separated by commas")
        if cells[0] in out:
            raise BadInput(field, f"line {n} repeats {cells[0]}")
        out[cells[0]] = cells[1:]
    return out


def parse_bom(text, field):
    rows = _rows(text, field, 4)
    for part, (_, qty, _) in rows.items():
        if not (qty.isascii() and qty.isdigit() and 0 < int(qty) <= 100000):
            raise BadInput(field, f"quantity of {part} must be a whole number from 1 to 100000")
    return rows


def _finding(kind, key, text, target, line):
    return {"kind": kind, "key": key, "text": text, "fix": {"target": target, "key": key, "line": line}}


def _bom_findings(plm, erp):
    out = []
    for part, (rev, qty, maker) in plm.items():
        line = f"{part},{rev},{qty},{maker}"
        if part not in erp:
            out.append(_finding("Missing in ERP", part, f"{part} rev {rev} x{qty} was released but is not "
                                "on the ERP bill, so it will not be planned or bought.", "erp_bom", line))
            continue
        erev, eqty, _ = erp[part]
        if erev != rev:
            out.append(_finding("Old revision", part, f"{part}: ERP has rev {erev}, engineering released "
                                f"rev {rev}.", "erp_bom", line))
        if int(eqty) != int(qty):
            out.append(_finding("Quantity differs", part, f"{part}: ERP has {eqty}, engineering released "
                                f"{qty}.", "erp_bom", line))
    for part in erp:
        if part not in plm:
            out.append(_finding("Removed part still in ERP", part, f"{part} is not on the released bill, "
                                "but ERP would still plan and buy it.", "erp_bom", None))
    for part, (_, _, maker) in erp.items():
        allowed = sample.APPROVED.get(part, [])
        if part in plm and maker not in allowed:
            rev, qty, good = plm[part]
            out.append(_finding("Manufacturer not approved", part, f"{part}: {maker} is not on the approved "
                                f"manufacturer list ({', '.join(allowed) or 'none listed'}).",
                                "erp_bom", f"{part},{rev},{qty},{good}"))
    return out


def _routing_findings(plm, erp):
    out = []
    for op, (name, wi) in plm.items():
        line = f"{op},{name},{wi}"
        if op not in erp:
            out.append(_finding("Operation missing", op, f"Operation {op} ({name}) is not in the ERP "
                                "routing, so the shop would skip it.", "erp_routing", line))
        elif erp[op][1] != wi:
            out.append(_finding("Old work instruction", op, f"Operation {op} ({name}): ERP points to "
                                f"instruction rev {erp[op][1]}, released is rev {wi}.", "erp_routing", line))
    for op, (name, _) in erp.items():
        if op not in plm:
            out.append(_finding("Extra operation", op, f"Operation {op} ({name}) is not in the released "
                                "routing.", "erp_routing", None))
    return out


def _affected(plm, decisions):
    change = sample.CHANGE
    out = []
    for order in sample.ORDERS:
        part = order["part"]
        if part == change["assembly"]:
            old = order["rev"] != change["to_rev"]
        elif part in plm:
            old = order["rev"] != plm[part][0]
        else:
            old = part in change["replaced"]
        if not old:
            continue
        choices = CHOICES[order["status"]]
        chosen = decisions.get(order["id"])
        out.append({**order, "choices": choices, "decision": chosen if chosen in choices else ""})
    return out


def check(body):
    if not isinstance(body, dict):
        raise BadInput("request", "send one JSON object")
    decisions = body.get("decisions") or {}
    if not isinstance(decisions, dict):
        raise BadInput("decisions", "send an object of order number to choice")
    plm = parse_bom(body.get("plm_bom"), "Engineering bill")
    erp = parse_bom(body.get("erp_bom"), "ERP bill")
    plm_ops = _rows(body.get("plm_routing"), "Engineering routing", 3)
    erp_ops = _rows(body.get("erp_routing"), "ERP routing", 3)
    findings = _bom_findings(plm, erp) + _routing_findings(plm_ops, erp_ops)
    orders = _affected(plm, decisions)
    keys = [("b", k) for k in plm.keys() | erp.keys()] + [("r", k) for k in plm_ops.keys() | erp_ops.keys()]
    bad = {("r" if f["fix"]["target"] == "erp_routing" else "b", f["key"]) for f in findings}
    match = 100 * (len(keys) - len(bad)) // len(keys)
    undecided = sum(1 for o in orders if not o["decision"])
    ready = not findings and not undecided
    record = ""
    if ready:
        c = sample.CHANGE
        record = "\n".join(
            [f"{c['id']}: {c['assembly']} rev {c['from_rev']} to rev {c['to_rev']}",
             f"ERP bill and routing match the release ({len(keys)} lines checked)."]
            + [f"{o['id']}: {o['decision']}" for o in orders])
    return {"findings": findings, "orders": orders, "match_percent": match, "undecided": undecided,
            "ready": ready, "record": record}


def sample_data():
    return {"change": sample.CHANGE, "approved": sample.APPROVED, "plm_bom": sample.PLM_BOM,
            "erp_bom": sample.ERP_BOM, "plm_routing": sample.PLM_ROUTING, "erp_routing": sample.ERP_ROUTING}
