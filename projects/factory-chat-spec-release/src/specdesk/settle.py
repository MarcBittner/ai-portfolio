"""Decides whether a bulk order may go out: what the client approved, what the factory last said, what the ERP holds."""
from .fields import FIELDS, SIDE, UNIT, fits, same_in_erp, say, t
from .reader import MOST, read
from .readings import check
from .remainder import left_over

VERSION = t("Approved sample", "批准样")
OPEN = {"changed", "refused", "unconfirmed", "question", "unclear", "missing", "waiting", "over", "check", "read"}


def _date(m: dict | None) -> dict:
    d = (m or {}).get("date") or ""
    return t(f" on {d}", f"（{d}）") if d else t("", "")


def _claims(item: dict):
    """All claims in order, with price changes worked out, plus the events and what each message leaves open."""
    aside = {d["claim"] for d in item["decisions"] if d["kind"] == "set_aside"}
    confirmed = {d["claim"] for d in item["decisions"] if d["kind"] == "confirm"}
    trusted, pending, events, loose, refused = [], [], [], [], []
    price = None
    rises: list[float] = []
    for i, m in enumerate(item["messages"]):
        r = read(m, item["unit"])
        events += [e | {"i": i, "msg": m["id"]} for e in r["events"]]
        found = r["claims"]
        for raw in m.get("readings") or []:
            c, why = check(m, raw)
            if not c:
                refused.append({"msg": m["id"], "field": str(raw.get("field")), "why": why})
                continue
            twin = [x for x in found if x["field"] == c["field"]]
            if any(x["value"] == c["value"] and c["stance"] in ("firm", x["stance"]) for x in twin):
                continue
            if c["id"] in confirmed:
                found = [*found, c]
            elif c["id"] not in aside and m["side"] != "us":
                pending.append(c | {"i": i})
        for c in found:
            c["i"] = i
            if c["id"] in aside:
                continue
            if c["field"] == "price" and m["side"] == "factory":
                if c["delta"] is not None:
                    if price is None:
                        c |= {"stance": "unclear", "note": t("A change, but no earlier price to change.",
                                                             "只说加减价，但前面没有报过价。")}
                    elif c["delta"] in rises:
                        c |= {"stance": "unclear", "note": t(
                            "The same change is named twice. Please give the full price, so it is not added twice.",
                            "同样的加价说了两次，请报完整单价，以免重复加。")}
                    else:
                        c["value"] = round(price + c["delta"], 4)
                        if not 0 < c["value"] <= MOST:
                            c |= {"stance": "unclear", "value": None, "note": t(
                                "This change leaves no price. Please give the full price.", "这样加减后没有价格了，请报完整单价。")}
                            trusted.append(c)
                            continue
                        c["sum"] = f"{price:.2f} {'+' if c['delta'] > 0 else '-'} {abs(c['delta']):.2f} = {c['value']:.2f}"
                if c["stance"] == "firm":
                    if c["delta"] is None:
                        rises.clear()
                    else:
                        rises.append(c["delta"])
                    price = c["value"]
            trusted.append(c)
        if m["side"] != "us":
            loose.append({"i": i, "msg": m["id"], "topics": r["mentions"], "numbers": r["unplaced"],
                          "read_by_person": any(c["id"] in aside for c in found),
                          "found": [c for c in found if c["id"] not in aside],
                          "words": {a: left_over(m["text"], r["understood"], a) for a in (False, True)}})
    return trusted, pending, events, loose, refused


def _approval(events: list[dict]) -> dict:
    """Which sample counts, and from which message on a new statement is a change."""
    samples = [e for e in events if e["type"] == "sample"]
    verdicts = [e for e in events if e["type"] in ("approval", "rejection")]
    last = verdicts[-1] if verdicts else None
    out = {"version": None, "cut": None, "at": last, "status": "missing", "newer": None}
    if not last:
        return out
    before = [s for s in samples if s["i"] < last["i"]]
    version = last["version"]
    if version is None:
        names = {s["version"] for s in before}
        if len(names) > 1:
            return out | {"status": "unclear"}
        version = names.pop() if names else None
    if last["type"] == "rejection":
        return out | {"status": "refused", "version": version}
    sent = [s for s in before if s["version"] == version]
    cut = sent[-1]["i"] if sent else last["i"]
    out |= {"version": version, "cut": cut, "status": "agreed"}
    newer = [s for s in samples if s["i"] > cut and s["version"] != version]
    if newer:
        out |= {"status": "changed", "newer": newer[-1]}
    return out


def _baseline(claims: list[dict], cut: int | None) -> dict | None:
    # After the sample a client who names another value may be complaining about it, so they must also agree to it.
    firm = [c for c in claims if c["stance"] == "firm" and (cut is None or c["i"] <= cut or c["side"] != "client" or c["assent"])]
    if cut is None:
        return next((c for c in reversed(firm) if c["side"] == "client"), None)
    later = [c for c in firm if c["side"] == "client" and c["i"] > cut]
    at = [c for c in firm if c["side"] in ("client", "factory") and c["i"] <= cut]
    return (later or at or [None])[-1]


def _last_word(claims: list[dict], field: str, base: dict | None) -> dict | None:
    """The factory's last statement. Turning down a value nobody approved is not a statement about the order."""
    mine = [c for c in claims if c["side"] == "factory"]
    while mine:
        i = mine[-1]["i"]
        now = [c for c in mine if c["i"] == i]
        for c in reversed(now):
            if c["stance"] != "refused":
                return c
        if base is None or any(c["value"] is None or _denies(field, base, c) for c in now):
            return now[-1]
        mine = [c for c in mine if c["i"] < i]
    return None


def _denies(field: str, base: dict, c: dict) -> bool:
    if FIELDS[field].get("rule") == "floor":
        return c["value"] <= base["value"] + 1e-6
    return fits(field, base, c | {"bound": None})


def _closing(base: dict | None, f: dict) -> set[int]:
    """The messages an agreement rests on. A model's reading was confirmed by a person who saw the message."""
    return {c["i"] for c in (base, f) if c and c["source"] == "rules"}


def _to_read(item: dict, loose: list[dict], ap: dict, closing: set[int], last: int, asked: list[dict]) -> list[dict]:
    """Messages that hold something nobody has accounted for."""
    read_ids = {d["msg"] for d in item["decisions"] if d["kind"] == "read"}
    cut = ap["cut"] if ap["cut"] is not None else -1
    approval = ap["at"]["i"] if ap["at"] and ap["at"]["type"] == "approval" else None
    out = []
    for x in loose:
        i = x["i"]
        if x["msg"] in read_ids or not (i > cut or i == approval):
            continue
        # A model's reading accounts for words only while a person is being asked about it.
        held = x["found"] + [c for c in asked if c["i"] == i]
        known = {c["field"] for c in held}
        by_model = any(c["source"] == "model" for c in held)
        topics = [f for f in x["topics"] if f not in known and not (f == "other" and by_model)]
        numbers = [u["text"] for u in x["numbers"] if not any(c["start"] <= u["start"] < c["end"] for c in held)]
        words = []
        if i == approval or ((i in closing and i > cut) or i > max(last, cut)) and not (by_model or x["read_by_person"]):
            words = x["words"][i == approval]
        if i == approval and not words:
            # "Approved, the pearls look lovely" is praise.
            topics = []
        if topics or numbers or words:
            out.append({"i": i, "msg": x["msg"], "topics": topics, "numbers": numbers, "words": words})
    return out


def _view(c: dict | None, field: str, item: dict) -> dict | None:
    if not c:
        return None
    m = item["messages"][c["i"]]
    keep = ("id", "msg", "i", "side", "value", "quote", "start", "end", "stance", "source", "note", "bound")
    text = say(field, c["value"], item["unit"]) if c["value"] is not None else t("not settled", "未明确")
    if c["bound"] == "min":
        text = t("at least " + text["en"], "至少" + text["zh"])
    if c["bound"] == "max":
        text = t("at most " + text["en"], "最多" + text["zh"])
    return {k: c[k] for k in keep} | {"text": text, "date": m.get("date", ""), "sum": c.get("sum")}


def _why_open(f: dict, name: str) -> tuple[str, dict]:
    """Status and sentence for a last factory statement that is not a plain yes."""
    q = f["quote"]
    if f["stance"] == "refused":
        return "refused", t(f"The factory says it cannot: “{q}”.", f"工厂表示做不到：“{q}”。")
    if f["stance"] == "question":
        return "question", t(f"The factory asked and is waiting for an answer: “{q}”.", f"工厂在问，还没有答复：“{q}”。")
    if f["stance"] == "conditional":
        return "unconfirmed", t(f"The factory tied it to a condition: “{q}”.", f"工厂附带了条件：“{q}”。")
    if f["stance"] == "hedged":
        return "unconfirmed", t(f"This is not a firm yes: “{q}”.", f"这不是明确答复：“{q}”。")
    return "unclear", t(f"“{q}”: {f['note']['en']}", f"“{q}”：{f['note']['zh']}")


def _reopens(field: str, base: dict, c: dict) -> bool:
    same = c["value"] is not None and fits(field, base, c | {"bound": None})
    return same if c["stance"] == "refused" else not (c["stance"] == "firm" and (same or c["assent"]))


def _client_row(field, claims, cut, item) -> dict:
    base = _baseline(claims, cut)
    f = _last_word(claims, field, base)
    name = FIELDS[field]["label"]
    row = {"approved": base, "factory": f, "target": None, "choice": False}
    what = say(field, base["value"], item["unit"]) if base else None
    asked = next((c for c in reversed(claims) if c["side"] == "client"), None)
    if not base and not f:
        return row | {"status": "missing", "reason": t("Nobody has written this down.", "双方都没有写明。"), "ask": "factory"}
    if asked and base and asked["i"] > base["i"] and _reopens(field, base, asked):
        return row | {"status": "question", "ask": "client", "reason": t(
            f"The client has reopened this: “{asked['quote']}”.", f"客户又提出：“{asked['quote']}”。")}
    if not base:
        return row | {"status": "missing", "ask": "client", "reason": t(
            "The client has never stated or approved this.", "客户从未写明或批准过。")}
    if not f:
        return row | {"status": "missing", "ask": "factory", "reason": t(
            f"The factory has never confirmed {what['en']}.", f"工厂从未确认过{what['zh']}。")}
    if f["stance"] != "firm":
        status, reason = _why_open(f, name)
        if status in ("unconfirmed", "unclear") and f["value"] is not None and not fits(field, base, f):
            reason = t(f"{reason['en']} The client approved {what['en']}.", f"{reason['zh']}客户批准的是{what['zh']}。")
        other = f["value"] is not None and not fits(field, base, f)
        return row | {"status": status, "reason": reason, "ask": "factory", "choice": other}
    before = [c for c in claims if c["side"] == "factory" and c["i"] < f["i"]]
    # A client who takes up the factory's own proposal needs no second yes from it.
    if f["i"] > base["i"] and fits(field, base, f) and not f["assent"] and before and not (before[-1]["stance"] == "firm" and fits(field, base, before[-1])):
        return row | {"status": "unconfirmed", "ask": "factory", "reason": t(
            f"The factory names {what['en']} but does not agree to it: “{f['quote']}”.",
            f"工厂提到{what['zh']}，但没有答应：“{f['quote']}”。")}
    if fits(field, base, f):
        return row | {"status": "agreed", "target": base["value"], "reason": t(
            "The approved value and the factory's last word are the same.", "批准值与工厂最后答复一致。")}
    now = say(field, f["value"], item["unit"])
    when = _date(item["messages"][f["i"]])
    if f["i"] < base["i"]:
        return row | {"status": "waiting", "ask": "factory", "reason": t(
            f"The client now wants {what['en']}. The factory last said {now['en']} and has not answered yet.",
            f"客户现在要{what['zh']}，工厂上次说的是{now['zh']}，还没有答复。")}
    was = t("approved", "批准的是") if cut is not None else t("asked for", "要求的是")
    return row | {"status": "changed", "ask": "factory", "choice": True, "reason": t(
        f"The client {was['en']} {what['en']}. The factory wrote {now['en']}{when['en']}. The client has not agreed to it.",
        f"客户{was['zh']}{what['zh']}，工厂{when['zh']}写的是{now['zh']}，客户还没有同意。")}


def _buyer_row(field, claims, item) -> dict:
    f = _last_word(claims, field, None)
    row = {"approved": None, "factory": f, "target": None, "choice": False, "ask": "factory"}
    limit = item.get(FIELDS[field]["limit"])
    if limit is not None:
        shown = say(field, limit, item["unit"])
        row["limit"] = t(f"limit {shown['en']}", f"上限{shown['zh']}") if field != "moq" else \
            t(f"order {shown['en']}", f"本单{shown['zh']}")
    if not f:
        return row | {"status": "missing", "reason": t("The factory has not quoted this.", "工厂还没有报。")}
    if f["stance"] != "firm":
        status, reason = _why_open(f, field)
        return row | {"status": status, "reason": reason}
    if limit is None or f["value"] <= limit + 1e-6:
        return row | {"status": "agreed", "target": f["value"], "reason": t("Within your limit.", "在预算范围内。")}
    now, top = say(field, f["value"], item["unit"]), say(field, limit, item["unit"])
    if any(d["kind"] == "accept" and d["field"] == field and abs(d["value"] - f["value"]) < 1e-6 for d in item["decisions"]):
        return row | {"status": "agreed", "target": f["value"], "accepted": True, "reason": t(
            f"Over the limit, accepted by the buyer at {now['en']}.", f"超出上限，采购已接受{now['zh']}。")}
    extra = t("", "")
    if field == "price":
        more = (f["value"] - limit) * item["qty"]
        extra = t(f" That is ¥{more:,.0f} more on this order.", f"本单多付{more:,.0f}元。")
    return row | {"status": "over", "reason": t(f"{now['en']} is over {top['en']}.{extra['en']}",
                                                f"{now['zh']}，超过{top['zh']}。{extra['zh']}")}


def _version_row(ap: dict, events: list[dict], item: dict) -> dict:
    v, status = ap["version"], ap["status"]
    msgs = item["messages"]
    reason, ask = {
        "missing": (t("No message from the client approves a sample.", "没有客户本人批准样品的消息。"), "client"),
        "unclear": (t("The client approved “the sample”, but more than one was sent. Please name the version.",
                      "客户说样品可以，但寄过不止一版，请写明是哪一版。"), "client"),
        "refused": (t("The client's last word on the sample is not an approval.", "客户对样品的最后答复不是批准。"), "factory"),
    }.get(status, (None, None))
    if status == "changed":
        n = ap["newer"]
        reason, ask = t(f"V{n['version']} was sent{_date(msgs[n['i']])['en']}, after the approved one. The client has not approved it.",
                        f"批准之后又寄了V{n['version']}{_date(msgs[n['i']])['zh']}，客户还没批准。"), "client"
    if status == "agreed":
        reason = t("The client's own message approves it.", "有客户本人的批准消息。")
        ref = [e for e in events if e["type"] == "reference" and e["i"] > ap["cut"]]
        if ref and not any(m["side"] == "factory" and _names(m, v) for m in msgs[ref[-1]["i"] + 1:]):
            status, ask = "unclear", "factory"
            reason = t("The factory will make it “like last time”. It must name the sample version.",
                       "工厂说“按上次的做”，请对方写明按哪一版样品。")
    at = ap["at"]
    seen = {"text": t(f"V{v}" if v else "not named", f"V{v}" if v else "未写版本"), "value": v, "msg": at["msg"],
            "date": msgs[at["i"]].get("date", ""), "quote": msgs[at["i"]]["text"], "side": "client"} \
        if at and at["type"] == "approval" else None
    return {"field": "version", "label": VERSION, "code": "SAMPLE_REV", "owner": "client", "status": status, "ask": ask,
            "reason": reason, "approved": seen, "factory": None, "target": v if status == "agreed" else None,
            "choice": False, "version": v, "newer": ap["newer"] and ap["newer"]["version"]}


def _names(m: dict, v: int | None) -> bool:
    low = m["text"].lower().replace(" ", "")
    return v is not None and (f"v{v}" in low or f"第{'零一二三四五六七八九'[v] if v < 10 else v}版" in low)


def _change(row: dict, item: dict) -> dict | None:
    if row["target"] is None:
        return None
    held = item["erp"]["record"].get(row["code"])
    if row["field"] == "version":
        same = held == row["target"]
    else:
        same = same_in_erp(row["field"], row["target"], held)
    if same:
        return None
    src = row["approved"] or row["factory"]
    impact = None
    if row["field"] == "price" and held:
        off = (row["target"] - held) * item["qty"]
        word = ("too low", "少算") if off > 0 else ("too high", "多算")
        impact = t(f"The ERP cost makes this order ¥{abs(off):,.0f} {word[0]}.", f"按ERP现在的成本，本单{word[1]}{abs(off):,.0f}元。")
    return {"impact": impact, "field": row["field"], "code": row["code"], "from": held, "to": row["target"], "from_text": row["erp"],
            "to_text": _text(row["field"], row["target"], item), "quote": src["quote"], "msg": src["msg"]}


def _text(field: str, value, item: dict) -> dict:
    return t(f"V{value}", f"V{value}") if field == "version" else say(field, value, item["unit"])


def evaluate(item: dict) -> dict:
    claims, pending, events, loose, refused = _claims(item)
    ap = _approval(events)
    record = item["erp"]["record"]
    routes = {d["field"]: d["to"] for d in item["decisions"] if d["kind"] == "route"}
    rows = [_version_row(ap, events, item)]
    closing, last, asked, shown = set(), -1, set(), set()
    for field, f in FIELDS.items():
        mine = [c for c in claims if c["field"] == field and c["side"] != "us"]
        waiting = [c for c in pending if c["field"] == field]
        if f["owner"] == "buyer":
            mine = [c for c in mine if c["side"] == "factory"]
            waiting = [c for c in waiting if c["side"] == "factory"]
        if field not in item["required"] and not mine and not waiting:
            continue
        row = _buyer_row(field, mine, item) if f["owner"] == "buyer" else _client_row(field, mine, ap["cut"], item)
        newest = max((c["i"] for c in mine), default=-1)
        if hold := next((c for c in reversed(waiting) if c["i"] >= newest), None):
            seen = _view(hold, field, item)
            asked.add(hold["id"])
            row |= {"status": "check", "check": seen, "target": None, "ask": None, "choice": False, "reason": t(
                f"The language model reads “{hold['quote']}” as {seen['text']['en']}. The rules could not. Is it right?",
                f"语言模型把“{hold['quote']}”读成{seen['text']['zh']}，规则没有读出。对吗？")}
        for c in (row["approved"], row["factory"]):
            last = max(last, c["i"] if c else -1)
        if row["status"] == "agreed":
            closing |= _closing(row["approved"], row["factory"])
        elif row["factory"]:
            shown.add(row["factory"]["i"])
        row |= {"field": field, "label": f["label"], "code": f["erp"], "owner": f["owner"],
                "history": [_view(c, field, item) for c in mine]}
        row["approved"], row["factory"] = _view(row["approved"], field, item), _view(row["factory"], field, item)
        rows.append(row)

    for r in rows:
        held = record.get(r["code"])
        r["erp"] = _text(r["field"], held, item) if held is not None else None
        r["blocks"] = r["status"] in OPEN
        if r["choice"]:
            r["ask"] = routes.get(r["field"], r["ask"])

    to_read = _to_read(item, loose, ap, closing - shown, last, [c for c in pending if c["id"] in asked])
    for x in to_read:
        x["topics"] = [FIELDS[f]["label"] if f in FIELDS else t("a change", "有改动") for f in x["topics"]]
        x["date"] = item["messages"][x["i"]].get("date", "")
        x["side"] = SIDE[item["messages"][x["i"]]["side"]]

    blockers = [r["field"] for r in rows if r["blocks"]] + [f"read:{x['msg']}" for x in to_read]
    changes = [c for r in rows if (c := _change(r, item))]
    targets = {r["code"]: r["target"] for r in rows if r["target"] is not None} | {"QTY": item["qty"]}
    released = item.get("released")
    if released:
        state = "stop" if blockers or targets != released["targets"] else "released"
    else:
        state = "hold" if blockers else "save" if changes else "ready"
    price = next((r["factory"]["value"] for r in rows if r["field"] == "price" and r["factory"]), None)
    return {"state": state, "blockers": blockers, "rows": rows, "changes": changes, "targets": targets, "to_read": to_read,
            "refused_readings": refused, "value": round(price * item["qty"], 2) if price else None,
            "quantity": t(f"{item['qty']:,} {UNIT[item['unit']]['en']}s", f"{item['qty']:,}{UNIT[item['unit']]['zh']}"),
            "approved_version": ap["version"]}
