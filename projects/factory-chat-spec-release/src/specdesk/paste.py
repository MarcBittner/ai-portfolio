"""Takes a pasted conversation and a pasted item record apart."""
import re

from .fields import BY_ERP, FIELDS
from .reader import normal

_DATE = r"(?P<date>\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?)"
_HEAD = re.compile(rf"^(?:{_DATE}(?:\s+\d{{1,2}}:\d{{2}}(?::\d{{2}})?)?\s+)?(?P<who>[^:：\d][^:：]{{0,29}}?)\s*[:：]\s*(?P<text>.*)$")
_EXPORT = re.compile(rf"^(?P<who>[^:：\d][^:：]{{0,29}}?)\s+{_DATE}\s+\d{{1,2}}:\d{{2}}(?::\d{{2}})?\s*$")
_GUESS = [("factory", re.compile(r"factory|supplier|工厂|供应商|厂", re.IGNORECASE)), ("client", re.compile(r"client|customer|客户|客人", re.IGNORECASE)),
          ("us", re.compile(r"\bus\b|\bwe\b|\bme\b|我", re.IGNORECASE))]


class BadPaste(ValueError):
    def __init__(self, en: str, zh: str) -> None:
        super().__init__(en)
        self.zh = zh


def conversation(text: str) -> dict:
    messages: list[dict] = []
    known: set[str] = set()
    # A line such as "镀层：1微米" looks like a speaker, so a short head counts only if it is not a spec word.
    spec = re.compile("|".join(re.escape(f["label"][k]) for f in FIELDS.values() for k in ("en", "zh"))
                      + r"|镀层|尺寸|数量|交期|单价|颜色|包装|备注|样品|plating|price|size|note|http|v\d", re.IGNORECASE)
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        m = _EXPORT.match(line) or _HEAD.match(line)
        who = m["who"].strip() if m else ""
        if m and (who in known or m["date"] or not spec.search(who)):
            known.add(who)
            date = re.sub(r"\D+", "-", m["date"]).strip("-") if m["date"] else ""
            messages.append({"who": who, "date": date, "text": m.groupdict().get("text") or ""})
        elif messages:
            messages[-1]["text"] = f"{messages[-1]['text']}\n{line}".strip()
        else:
            raise BadPaste(f"Line {n} does not say who is speaking. Start it with a name and a colon, for example “Factory: ”.",
                           f"第{n}行没有写是谁说的。请以名字加冒号开头，例如“工厂：”。")
    messages = [m for m in messages if m["text"]]
    if not messages:
        raise BadPaste("There is no message in this text.", "这段文字里没有消息。")
    if len(messages) > 200:
        raise BadPaste("That is more than 200 messages. Paste the part about this item.", "超过200条消息，请只粘贴与此款有关的部分。")
    if any(len(m["text"]) > 4000 for m in messages):
        raise BadPaste("One message is longer than 4,000 characters.", "有一条消息超过4,000字。")
    names = list(dict.fromkeys(m["who"] for m in messages))
    guess = {w: next((side for side, rx in _GUESS if rx.search(w)), "") for w in names}
    return {"messages": messages, "speakers": [{"name": w, "side": guess[w]} for w in names]}


def record(text: str) -> dict:
    out: dict = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = re.split(r"\s*[,=\t:，：]\s*", line.strip(), maxsplit=1)
        if len(parts) != 2:
            raise BadPaste(f"ERP line {n}: write a code and a value, for example “PLATE_UM, 0.5”.", f"ERP第{n}行：请写字段和数值，例如“PLATE_UM, 0.5”。")
        code, value = parts[0].upper(), normal(parts[1].strip())
        if not value:
            continue
        out[code] = value_for(code, value, f"ERP line {n}")
    return out


def value_for(code: str, value, where: str):
    if code != "SAMPLE_REV" and code not in BY_ERP:
        raise BadPaste(f"{where}: unknown code {code[:30]}. Known: {', '.join([*BY_ERP, 'SAMPLE_REV'])}.",
                       f"没有{code[:30]}这个字段。可用：{'、'.join([*BY_ERP, 'SAMPLE_REV'])}。")
    if code != "SAMPLE_REV" and FIELDS[BY_ERP[code]]["kind"] == "enum":
        options = FIELDS[BY_ERP[code]]["options"]
        for key, label in options.items():
            if str(value).lower() in (key, label["en"].lower(), normal(label["zh"])):
                return key
        raise BadPaste(f"{where}: {code} must be one of {', '.join(options)}.", f"{code}只能是：{'、'.join(options)}。")
    try:
        n = float(str(value).lstrip("v").replace(",", ""))
    except ValueError:
        n = -1
    if not 0 < n < 1e7:
        raise BadPaste(f"{where}: {code} must be a number above zero.", f"{code}必须是大于零的数字。")
    if code == "SAMPLE_REV":
        if n != int(n) or n > 99:
            raise BadPaste(f"{where}: SAMPLE_REV must be a whole number up to 99.", "SAMPLE_REV必须是99以内的整数。")
        return int(n)
    return n
