"""The messages that would settle the open points: Chinese for the factory, English for the client.

The client's message never mentions cost, and the factory's never gives away our limit.
"""
import re

from .fields import say, t
from .settle import evaluate

LEAK = {"client": re.compile(r"¥|\$|\bprice|\bcost|\bmargin|yuan|\brmb\b|\bcny\b|单价|成本|利润", re.IGNORECASE),
        "factory": re.compile(r"our (?:limit|budget) is|(?:上限|预算)(?:是|为)", re.IGNORECASE)}
HOLD = {"client": "until you answer", "factory": "请先不要开始大货"}


def _factory(r: dict, item: dict) -> tuple[dict, dict | None]:
    """One numbered point for the factory, and the value it must contain."""
    _name, f = r["label"], r["factory"]
    a = r["approved"]
    if r["field"] == "version":
        v = r["version"]
        if r["status"] == "refused":
            return t("the last sample was not approved. Please say when the next version can be sent.",
                     "最后一版样品没有通过，请告知下一版什么时候寄。"), None
        return t(f"please make bulk to sample V{v}. Reply “bulk to V{v}”.", f"大货请按V{v}样品做，请回复“大货按V{v}样品做”。"), t(f"V{v}", f"V{v}")
    if r["status"] == "over":
        return t(f"you quoted {f['text']['en']}. That is over what we can accept. Please send your best figure.",
                 f"您报的是{f['text']['zh']}，超出我们能接受的范围，请报最终数。"), f["text"]
    if not a:
        if not f:
            return t("please write down the exact value.", "请写明准确数值。"), None
        why = f["note"] or t("Please write the exact value.", "请写明准确数值。")
        return t(f"you wrote “{f['quote']}”. {why['en']}", f"您写的是“{f['quote']}”。{why['zh']}"), None
    want = a["text"]
    if r["status"] == "changed":
        return t(f"the approved sample is {want['en']}; you now write {f['text']['en']}. Please make bulk with {want['en']}. "
                 "Reply with a clear yes, or say that you cannot.",
                 f"批准样是{want['zh']}，您现在写的是{f['text']['zh']}。大货请按{want['zh']}做。请明确回复“确认{want['zh']}”，或直接写做不到。"), want
    if r["status"] == "waiting":
        return t(f"the client now wants {want['en']}. Can you do it? Please say yes or no.",
                 f"客户现在要{want['zh']}，能不能做？请明确回复能或不能。"), want
    if r["status"] == "unclear":
        return t(f"the approved sample is {want['en']}; you wrote “{f['quote']}”. {f['note']['en']}",
                 f"批准样是{want['zh']}，您写的是“{f['quote']}”。{f['note']['zh']}"), want
    if not f:
        return t(f"please confirm {want['en']} for bulk.", f"大货请按{want['zh']}做，请确认。"), want
    return t(f"the approved sample is {want['en']}; you wrote “{f['quote']}”. Is {want['en']} certain for bulk? "
             "Please answer yes or no.",
             f"批准样是{want['zh']}，您写的是“{f['quote']}”。大货能不能保证{want['zh']}？请明确回复能或不能。"), want


def _client(r: dict, item: dict) -> tuple[dict, dict | None]:
    f, a = r["factory"], r["approved"]
    if r["field"] == "version":
        if r["status"] == "changed":
            n, v = r["newer"], r["version"]
            return t(f"you approved V{v}, and V{n} was sent after that. Do you approve V{n}, or should bulk follow V{v}?",
                     f"您批准的是V{v}，之后又寄了V{n}。您批准V{n}，还是大货按V{v}做？"), t(f"V{n}", f"V{n}")
        return t("which sample version do you approve for bulk? Please name it, for example “V2 is approved”.",
                 "请写明批准哪一版样品做大货，例如“批准V2”。"), None
    if a and f and f["value"] is not None:
        return t(f"you approved {a['text']['en']}. The factory now offers {f['text']['en']}. "
                 f"Do you accept {f['text']['en']}, or must it stay {a['text']['en']}?",
                 f"您批准的是{a['text']['zh']}，工厂现在提出{f['text']['zh']}。您接受{f['text']['zh']}，还是必须保持{a['text']['zh']}？"), f["text"]
    if f and f["value"] is not None:
        return t(f"the factory plans {f['text']['en']}. Is that what you want?",
                 f"工厂准备按{f['text']['zh']}做，是您要的吗？"), f["text"]
    return t("which value do you want for bulk?", "大货您要哪个数值？"), a and a["text"]


def build(item: dict, ev: dict) -> dict:
    out = {}
    for to, point in (("factory", _factory), ("client", _client)):
        rows = [r for r in ev["rows"] if r["blocks"] and r["ask"] == to]
        points, must = [], []
        for r in rows:
            text, value = point(r, item)
            points.append(t(f"{r['label']['en']}: {text['en']}", f"{r['label']['zh']}：{text['zh']}"))
            must += [value] if value else []
        for x in ev["to_read"] if to == "factory" else []:
            m = item["messages"][x["i"]]
            if m["side"] == "factory":
                if not x["topics"] and not x["numbers"]:
                    points.append(t(f"you wrote “{m['text']}”. Does this change a spec, the price or the lead time? Please write what changes.",
                                    f"您写的是“{m['text']}”。这会影响规格、单价或交期吗？请写明改了什么。"))
                    continue
                points.append(t(f"you wrote “{m['text']}”. Please write the exact item, value and unit.",
                                f"您写的是“{m['text']}”，请写明具体项目、数值和单位。"))
        if not points:
            continue
        sku, name = item["sku"], item["name"]
        en = "\n".join(f"{i}. {p['en']}" for i, p in enumerate(points, 1))
        zh = "\n".join(f"{i}. {p['zh']}" for i, p in enumerate(points, 1))
        if to == "factory":
            text = t(f"Hello, about the bulk order for {sku}. Please answer each point:\n{en}\n"
                     "If the unit price or lead time changes, write the new figure. Please do not start bulk before we confirm.",
                     f"您好，关于{sku}大货，请逐条回复：\n{zh}\n单价或交期如有变化，请写明新的数字。我们确认之前，请先不要开始大货。")
        else:
            text = t(f"Hello, we need your decision on {name['en']} ({sku}) before bulk starts:\n{en}\n"
                     "We are holding production until you answer.",
                     f"您好，{name['zh']}（{sku}）大货开始前需要您决定：\n{zh}\n收到您的答复前，我们先不生产。")
        out[to] = {"text": text, "must": must}
    return out


def problem(to: str, draft: str, template: dict, must: list[dict]) -> dict | None:
    """Why a model's wording may not be used; None when it may."""
    lang = "zh" if to == "factory" else "en"

    def flat(s: str) -> str:
        return re.sub(r"\s", "", s).lower()

    for m in must:
        if flat(m[lang]) not in flat(draft):
            return t(f"it left out {m[lang]}", f"漏了{m[lang]}")
    known = set(re.findall(r"\d+(?:\.\d+)?", template[lang].replace(",", "")))
    extra = [n for n in re.findall(r"\d+(?:\.\d+)?", draft.replace(",", "")) if n not in known]
    if extra:
        return t(f"it added the number {extra[0]}", f"多了数字{extra[0]}")
    if LEAK[to].search(draft):
        return t("it mentioned price or our limit", "提到了价格或我们的上限")
    if flat(HOLD[to]) not in flat(draft):
        return t("it dropped the request to hold production", "漏了暂停生产的要求")
    if not re.search(r"[?？]|请", draft):
        return t("it asked nothing", "没有提问")
    if (lang == "zh") != bool(re.search(r"[\u4e00-\u9fff]{4}", draft)):
        return t("it is in the wrong language", "语言不对")
    return None


def order_sheet(item: dict, record: dict, version: int, revision: int) -> dict:
    """Printed from the record the ERP gave back, not from what the desk meant to write."""
    ev = evaluate(item)
    lines = []
    for r in ev["rows"]:
        src = r["approved"] or r["factory"]
        held = record[r["code"]]
        lines.append({"label": r["label"], "code": r["code"], "quote": src["quote"], "date": src["date"], "side": src["side"],
                      "text": t(f"V{held}", f"V{held}") if r["field"] == "version" else say(r["field"], held, item["unit"]),
                      "accepted": r.get("accepted", False)})
    notes = [t(f"Reading set aside by a person: {d['reason']}", f"人工排除一处读数：{d['reason']}")
             for d in item["decisions"] if d["kind"] == "set_aside"]
    return {"sku": item["sku"], "name": item["name"], "quantity": ev["quantity"], "erp_version": version,
            "revision": revision, "lines": lines, "notes": notes}
