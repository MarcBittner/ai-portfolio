"""Reads one trade message, Chinese or English, into claims about the item. Rules only; no model.

A value is taken only when the message settles it. Two choices, a range, a unit that means two things or a
price without a basis become "unclear", and numbers nobody can place are returned instead of dropped.
"""
import math
import re
from functools import lru_cache

from .fields import INCH, MICRO_INCH, t

_TRAD = "鍍銀銅鋼鏽鏈長單價對隻個條貨應該確認無鎳鋯貝樣訂數麥過沒問題嗎還兩萬塊稅漲會儘盡約幾內開費運時間週殼線為這點後淨們厘變換減"
_SIMP = "镀银铜钢锈链长单价对只个条货应该确认无镍锆贝样订数麦过没问题吗还两万块税涨会尽尽约几内开费运时间周壳线为这点后净们厘变换减"
_MAP = {ord(a): b for a, b in zip(_TRAD, _SIMP, strict=True)}
_MAP |= {c: chr(c - 0xFEE0) for c in range(0xFF01, 0xFF5F)}
_MAP |= {0x3000: " ", 0xA0: " ", ord("μ"): "µ", ord("￥"): "¥", ord("″"): '"', ord("”"): '"', ord("“"): '"',
         ord("’"): "'", ord("～"): "~", ord("–"): "-", ord("—"): "-"}
_MAP |= {c: chr(c + 32) for c in range(65, 91)}


def normal(text: str) -> str:
    """Same length as the input, so that positions found here are positions in the original."""
    return text.translate(_MAP)


_ZH = "零〇一二两三四五六七八九十百千万半点"
# Never starts inside a number and never gives digits back, or a long row of digits would take a minute to read.
NUM = (rf"(?P<n>(?<!\d)(?:\d{{1,3}}(?:,\d{{3}})++(?!\d)|\d++)(?:\.\d++)?\s?[百千万k]?|(?<![{_ZH}])[{_ZH}]++)")
MOST = 1e7
END = r"(?![a-z])"
_RANGE = re.compile(rf"(?:\d|[{_ZH}])\s*(?:微米|µm|um|寸|mm|天|元)?\s*(?:-|~|到|至|/|\bto\b)\s*$")
_CJK = {c: i for i, c in enumerate("零一二三四五六七八九")} | {"〇": 0, "两": 2}
_MUL = {"十": 10, "百": 100, "千": 1000, "万": 10000, "k": 1000}


def number(s: str) -> float | None:
    s = s.replace(",", "").replace(" ", "")
    if len(s) > 15:
        return None
    if m := re.fullmatch(r"(\d+(?:\.\d+)?)([百千万k]?)", s):
        return float(m[1]) * _MUL.get(m[2], 1)
    if s == "半":
        return 0.5
    if "点" in s:
        whole, _, rest = s.partition("点")
        if not rest or any(c not in _CJK for c in rest):
            return None
        head = number(whole)
        return None if head is None else head + float("0." + "".join(str(_CJK[c]) for c in rest))
    total = part = 0
    digit = None
    for c in s:
        if c in _CJK:
            digit = _CJK[c]
        elif c == "万":
            total, part, digit = (total + part + (digit or 0)) * 10000, 0, None
        elif c in _MUL:
            part, digit = part + (1 if digit is None else digit) * _MUL[c], None
        else:
            return None
    return float(total + part + (digit or 0)) if s else None


# Phrases that hold a "no" without refusing anything.
_HARMLESS = re.compile(r"没问题|不是问题|不变|没有问题|no problem|not a problem|不好意思|不含税|不含镍|没有镍|no nickel|不锈钢|"
                       r"不能?(?:低于|少于|小于|超过|大于|高于|多于)|no less than|no more than|not (?:less|more) than")
_REFUSED = re.compile(r"做不|达不到|不(?:同意|接受|建议|够|肯|需要)|不能|不可以|不行|没法|无法|没货|缺货|没有|不做|不是|不要|不用|不再|停产|"
                      r"can ?not|can't|unable|\bnot\b|no longer|out of stock|won't|isn't|don't|\bnever\b|\bwithout\b")
_HEDGE = re.compile(r"应该|差不多|大概|尽量|可能|估计|左右|问题不大|争取|看看|试试|原则上|基本上|大约|probably|\babout\b|\baround\b|"
                    r"roughly|approx|\btry\b|maybe|\bthink\b|hopefully|more or less|\bmight\b|最好|preferably|"
                    r"问一下|问下|问问|商量|确认一下|研究|考虑|不确定|说不准|不好|不太|保证不了|不保证|不敢|看情况|到时候|再说|回头|努力|"
                    r"想办法|难|太|没必要|浪费|成本|加钱|check|not sure|\bask|see if|confirm later|look into|difficult|"
                    r"\bhard\b|expensive|\btoo\b")
# From the client "we want" and "should be" are requirements; from the factory they are wishes.
_HEDGE_FACTORY = re.compile(r"\bshould\b|希望|建议|\bhope|suggest|recommend|propose|\bwould like\b")
_ASSENT = {
    "factory": re.compile(r"确认|可以|能做|会做|没问题|没有问题|好的|好[,，]|^行|行[,，]|按|照|大货做|改|恢复|收到|等货|用|\bok(?:ay)?\b|\byes\b|"
                          r"\bsure\b|confirm|\bcan\b|\bwill\b|agree|no problem|understood"),
    "client": re.compile(r"\bok(?:ay)?\b|\bfine\b|accept|approve|agree|please|\bchange|\bneed|\bmake\b|\bwant\b|should be|\bmust\b|go with|"
                         r"\bkeep\b|可以|接受|同意|请|改|要|没问题|确认"),
}
_QUESTION = re.compile(r"\?|吗|是吧|对吧|对不对|为什么|怎么|呢|\bwhy\b|能不能|可不可以|是否|行不行|要不要|好不好")
_IF = re.compile(r"如果|要是|假如|的话|前提|除非|\bif\b|provided|unless")
_PAST = re.compile(r"原来|之前|以前|上次|previously|originally|used to|\bwas\b")
_REPLACES = re.compile(r"改成|改为|改到|换成|换为|变成|降到|降为|changed? to|down to|reduced? to|switch(?:ed)? to")
_INSTEAD = re.compile(r"代替|替代|instead of|rather than")
_OR = re.compile(r"或|还是|\bor\b")
_MIN = re.compile(r"不能?(?:低于|少于|小于)|至少|以上|at least|\bmin(?:imum)?\b|(?:no|not) less than")
_MAX = re.compile(r"不能?(?:超过|大于|高于|多于)|最多|以内|at most|\bmax(?:imum)?\b|up to|(?:no|not) more than")
_CHANGE = re.compile(r"改(?!天)|换|薄|厚|调整|代替|替代|不一样|不同|chang|switch|thinner|thicker|different|replac|substitut|adjust")
_UNCHANGED = re.compile(r"不变|不改|unchanged|the same")

_ENUMS = [
    ("material", "silver925", r"(?:s|足)?925(?:\s*(?:sterling )?silver|\s*银)?(?!\d)|sterling silver"),
    ("material", "brass", r"黄铜|\bbrass\b"),
    ("material", "zinc", r"锌合金|zinc alloy"),
    ("material", "steel316", r"316l?(?!\d)"),
    ("material", "steel304", r"304(?!\d)"),
    ("material", "steel201", r"201(?!\d)(?=\s*(?:不锈|钢|stainless|steel))"),
    ("material", None, r"(?<!黄)铜|\bcopper\b"),
    ("nickel_free", "yes", r"无镍|不含镍|没有镍|nickel[- ]free|no nickel"),
    ("nickel_free", "no", r"(?<!不)含镍|contains nickel"),
    ("stone", "freshwater_pearl", r"淡水珍珠|淡水珠|freshwater pearls?"),
    ("stone", "shell_pearl", r"贝珠|shell pearls?"),
    ("stone", "glass_pearl", r"玻璃珠|玻璃珍珠|glass pearls?"),
    ("stone", "cz", r"锆石|\bczs?\b|cubic zirconia"),
    ("stone", "moissanite", r"莫桑石|莫桑钻|moissanites?"),
    ("finish", "rhodium", r"镀铑|电铑|rhodium"),
    ("finish", "powder", r"喷塑|喷粉|powder[- ]coat(?:ed|ing)?"),
]
_ENUMS = [(f, v, re.compile(p)) for f, v, p in _ENUMS]
_GOLD = re.compile(r"(?P<pre>镀|电|注|包)?\s*(?P<k>9|10|14|18|22|24)k\s*(?P<rose>玫瑰|rose)?\s*(?P<gold>金|gold)?\s*"
                   r"(?P<post>电?镀|包金|plat(?:ed|ing)|vermeil|filled)?")
_UNCLEAR_ENUM = {
    "material": t("铜 or copper can mean brass or red copper. Please name the alloy.", "“铜”可以是黄铜也可以是紫铜，请写明合金。"),
    "finish": t("Gold with no word for plating can be solid gold or only the colour. Please say which.",
                "只写K金，可能是真金，也可能只是颜色，请写明。"),
}

_THICK = re.compile(rf"{NUM}\s*(?P<u>微米|咪|µm|um{END}|microns?{END}|mic{END}|微英寸|µ\"|u\"|u''|麦|迈|µin{END}|"
                    rf"micro-?inch(?:es)?{END}|u{END})")
_DIM = re.compile(rf"{NUM}\s*(?P<u>毫米|mm{END}|厘米|公分|cm{END}|英寸|寸|吋|inch(?:es)?{END}|in{END}|\")")
_DIM_MM = {"毫米": 1, "mm": 1, "厘米": 10, "公分": 10, "cm": 10}
_DIM_WORDS = [
    ("extender", r"延长链|尾链|调节链|(?:extender|extension)(?: chain)?"),
    ("stone_size", r"锆石|石头|石料|主石|珍珠|贝珠|珠|钻|stone|pearl|\bcz\b"),
    ("length", r"链长|(?<!延长)(?<!尾)(?<!调节)链|长度|(?<!extender )(?<!extension )chain|length|necklace|\blong\b"),
    (None, r"吊坠|pendant|宽|width|\bwide\b|厚|thick|直径|diameter|高|height|圈口"),
]
_DIM_WORDS = [(f, re.compile(p)) for f, p in _DIM_WORDS]
_WEIGHT = re.compile(rf"{NUM}\s*(?P<u>克(?!拉)|g{END}|grams?{END})")
_CAP = re.compile(rf"{NUM}\s*(?P<u>毫升|ml{END}|盎司|oz{END})")
_BASIS = (r"只|个|件|条|对|副|双|打|pcs?(?![a-z])|pieces?(?![a-z])|pairs?(?![a-z])|dozen|ea(?:ch)?(?![a-z])")
_PRICE = re.compile(rf"(?P<c1>¥|rmb|usd|us\$|\$)?\s*{NUM}\s*(?P<c2>元|块|rmb|usd|美金|美元|人民币)?"
                    rf"(?:\s*(?:/|每|一|per\s|an?\s)?\s*(?P<b>{_BASIS}))?")
_METAL = re.compile(r"[金银铜钢]价|每克|/\s*(?:克|g(?![a-z]))|per gram|(?:gold|silver|copper|steel) price")
_EACH = re.compile(rf"(?:每|一|per\s)\s*(?P<b>{_BASIS})")
_PER = {"对": 2, "副": 2, "双": 2, "打": 12}
_MOQ_WORD = re.compile(r"起订|moq|最低订|最少订|minimum order")
_QTY = re.compile(rf"{NUM}\s*(?P<b>{_BASIS})?")
_LEAD_WORD = re.compile(r"交期|货期|交货|出货|生产|大货|lead ?time|deliver|\bship|production")
_LEAD = re.compile(rf"{NUM}\s*个?\s*(?P<u>工作日|working days?|business days?|天|日(?!期)|days?|周|weeks?|星期|月(?!\s*\d)|months?)")
_VAGUE = re.compile(r"年前|年后|月底|月初|尽快|asap|before (?:chinese|lunar) new year|end of (?:the )?month")
_FEE = re.compile(r"费|\bfees?\b|mou?ld|tooling|freight|\btotal\b|总价|总额|定金|deposit|合计|charge")
_SAMPLE_WORD = re.compile(r"样|sample")
_PRICE_WORD = re.compile(r"单价|价格|报价|出厂价|\bprice|\bcost|fob|\bquot")
_UP = re.compile(r"(?:加|涨|贵|多|上调|\+|extra|\badd|\bplus|\bup by|increase(?: by)?|\bmore)[了要收价约]*\s*$")
_DOWN = re.compile(r"(?:降|减|便宜|少|less|\boff|down by|reduce(?: by)?)[了价]*\s*$")

_TOPIC = {
    "thickness": r"镀层|电镀|plating",
    "material": r"材质|材料|material",
    "price": r"单价|价格|涨价|加价|\bprice",
    "lead": r"交期|货期|lead ?time",
    "moq": r"起订|moq",
    "length": r"链长|chain length",
    "stone": r"石头|珍珠|珠子|\bstones?\b|\bpearls?\b",
}
_TOPIC = {k: re.compile(p) for k, p in _TOPIC.items()}

_VERSION = re.compile(r"(?:\bv|(?<=[^a-z])v|version|sample|样品?)\s?(\d{1,2})(?!\d|天|日|个|件|月|周|\s*(?:days?|pcs|weeks?|pieces?))"
                      r"|第([一二三四五六七八九\d])版")
_SENT = re.compile(r"寄|发出|发给|完成|做好|sent|ship|send|ready|attached|here is")
_APPROVE = re.compile(r"\bapproved?\b|sign(?:ed)? off|good to go|go ahead|批准|确认|通过|认可")
# Without a version or the word sample, "approved" may be about one value and 确认 may only confirm receipt.
_BARE_APPROVAL = re.compile(r"^\W*(?:all )?approved\b(?! for)")
_NOT_YET = re.compile(r"\bwill\b|\bbefore\b|\bafter\b|pending|\bto approve\b|待|等|还没|尚未|之前|之后|再确认|请确认|\bonce\b|\bwhen\b")
_REJECT = re.compile(r"(?:\bnot\b|n't\b|\bnever\b|\bnobody\b|\bno one\b)[^.]{0,16}approve|\bdisapprove|\breject|"
                     r"[不未没](?:有|被)?(?:批准|确认|通过|认可)")
_REFERENCE = re.compile(r"(?:按|照|跟|和)(?:着)?(?:上次|以前|之前|原来|老样子)[^,。;]{0,4}(?:做|一样|的)|照旧|同上|"
                        r"same as (?:last|before|previous)|as (?:per )?last time|as before")
_IGNORED_NUMBERS = re.compile(
    r"\d{4}[-/年.]\d{1,2}(?:[-/月.]\d{1,2}日?)?|\d{1,2}月\d{1,2}[日号]?|\d{1,2}:\d{2}|(?<![a-z])v\s?\d+|第\s?\d+\s?版|\bpo ?#?\d+|[a-z]{1,4}-?\d{2,}[a-z\d-]*|"
    r"\d{1,2}(?:st|nd|rd|th)\b|\b\d{1,2} (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*|"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{1,2}\b")


def _segments(text: str):
    """Yields (sentence start, sentence end, [(start, end), ...]) in the normalised text."""
    pos = 0
    for m in re.finditer(r"[。!?;\n]+|\.(?=\s|$)|$", text):
        if m.end() > pos:
            parts, start = [], pos
            cut = r"(?<!\d),|,(?!\d{3}(?!\d))|、|\+(?=\s*[\d一二两三四五六]+\s*(?:寸|英寸|in|cm|mm|\"))|但是|但|不过|\bbut\b|\band\b|\bwith\b"
            for c in re.finditer(cut, text[pos:m.start()]):
                parts.append((start, pos + c.start()))
                start = pos + (c.end() if c[0] in (",", "、", "+") else c.start())
            parts.append((start, m.start()))
            yield pos, m.end(), [(a, b) for a, b in parts if text[a:b].strip()]
        pos = m.end()


def _basis(b: str | None) -> int | None:
    if not b:
        return None
    if b in _PER:
        return _PER[b]
    return 2 if b.startswith("pair") else 12 if b.startswith("do") else 1


def _nearest_dim(seg: str, a: int, b: int):
    best = None
    for field, rx in _DIM_WORDS:
        for w in rx.finditer(seg):
            gap = a - w.end() if w.end() <= a else w.start() - b
            if best is None or gap < best[0]:
                best = (gap, field)
    return best


def read(msg: dict, unit: str) -> dict:
    raw, side = msg["text"], msg["side"]
    text = normal(raw)
    claims, unplaced, vague, answered, dates = [], [], set(), [], []
    per_unit = 2 if unit == "pair" else 1

    for s0, s1, segs in _segments(text):
        sentence = text[s0:s1]
        asked, conditional = bool(_QUESTION.search(sentence)), bool(_IF.search(sentence))
        assent = side != "us" and bool(_ASSENT[side].search(sentence))
        found, loose_hedge, last_dim = [], False, None
        for a, b in segs:
            seg = text[a:b]
            used: list[tuple[int, int]] = []
            here = []

            def add(field, m, value, _here=here, _used=used, _seg=seg, _a=a, _b=b, **extra):
                before = _seg[max(0, m.start() - 20):m.start()]
                note = extra.pop("note", None)
                if field in _NUMERIC and _RANGE.search(before):
                    value, note = None, t("This is a range, not one value. Please give the value that is certain.",
                                          "这是范围，不是确定值，请写明能保证的数值。")
                if field in _NUMERIC and value is not None and not 0 < value <= MOST:
                    value, note = None, t("This cannot be the real figure. Please write it again.", "这个数字不对，请重新写明。")
                _used.append(m.span())
                lead = len(m[0]) - len(m[0].lstrip())
                _here.append({"field": field, "value": value, "start": _a + m.start() + lead, "end": _a + m.end(),
                                  "seg": (_a, _b), "note": note, "bound": None, "delta": extra.get("delta")})

            for field, value, rx in _ENUMS:
                for m in rx.finditer(seg):
                    add(field, m, value, note=None if value else _UNCLEAR_ENUM[field])
            for m in _GOLD.finditer(seg):
                if not (m["gold"] or m["pre"] or m["post"]):
                    continue
                how = "filled" if m["pre"] == "包" or m["post"] in ("包金", "filled") else "plated" \
                    if m["pre"] or m["post"] else None
                value = f"{'rose' if m['rose'] else 'gold'}{m['k']}_{how}" if how else None
                if value not in _GOLDS:
                    value = None
                add("finish", m, value, note=None if value else _UNCLEAR_ENUM["finish"])

            for m in _THICK.finditer(seg):
                n, u = number(m["n"]), m["u"]
                if n is None:
                    continue
                if u == "u":
                    add("thickness", m, None, note=t(
                        f"Platers use U for micro-inch, so this is {n * MICRO_INCH:.3g} µm. Buyers often read it as "
                        f"{n:g} µm. Please give the figure in µm.",
                        f"电镀行业的U指微英寸，即{n * MICRO_INCH:.3g}微米；买家常当成{n:g}微米。请用微米写明。"))
                else:
                    micron = u.startswith(("微米", "咪", "µm", "um", "micron")) or u == "mic"
                    add("thickness", m, n if micron else n * MICRO_INCH)
            for m in _DIM.finditer(seg):
                n = number(m["n"])
                near = _nearest_dim(seg, *m.span()) or last_dim
                if n is None or near is None or near[1] is None:
                    continue
                last_dim = near
                add(near[1], m, n * _DIM_MM.get(m["u"], INCH))
            for m in _WEIGHT.finditer(seg):
                if (n := number(m["n"])) is not None:
                    add("weight", m, n)
            for m in _CAP.finditer(seg):
                if (n := number(m["n"])) is not None:
                    add("capacity", m, n * (29.5735 if m["u"] in ("oz", "盎司") else 1))

            no_price = _FEE.search(seg) or _METAL.search(seg)
            each = _EACH.search(seg)
            for m in _PRICE.finditer(seg):
                n = number(m["n"])
                if n is None or not (m["c1"] or m["c2"]) or no_price:
                    continue
                basis = _basis(m["b"] or (each and each["b"]))
                before = seg[max(0, m.start() - 20):m.start()]
                sign = 1 if _UP.search(before) else -1 if _DOWN.search(before) else 0
                note = None
                if (m["c1"] or "") in ("usd", "us$", "$") or (m["c2"] or "") in ("usd", "美金", "美元"):
                    note = t("Quoted in US dollars; this item is bought in yuan. Please give the yuan price.",
                             "报价是美元，本款按人民币采购，请报人民币价。")
                elif re.search(r"不含税|未税|(?:excl|without|before|ex)\w*\.? (?:tax|vat)", seg):
                    note = t("Price without tax; we compare prices with tax. Please give the price with tax.",
                             "是不含税价，我们按含税价比较，请报含税价。")
                elif basis is None and per_unit == 2:
                    note = t("No word for per single or per pair. One is double the other. Please say which.",
                             "没写每只还是每对，差一倍，请写明。")
                value = None if note else n * per_unit / (basis or 1)
                if sign:
                    if n > MOST:
                        continue
                    add("price", m, None, note=note, delta=None if note else sign * value)
                else:
                    add("price", m, value, note=note)

            if w := _MOQ_WORD.search(seg):
                hits = [m for m in _QTY.finditer(seg) if number(m["n"]) is not None and not _overlaps(m, used)]
                hits.sort(key=lambda m: (not m["b"], abs(m.start() - w.end())))
                if hits:
                    m, n = hits[0], number(hits[0]["n"])
                    basis = _basis(m["b"])
                    if basis is None and per_unit == 2:
                        add("moq", m, None, note=t("No word for singles or pairs. Please say which.", "没写只还是对，请写明。"))
                    else:
                        add("moq", m, n * (basis or 1) / per_unit)

            if not _SAMPLE_WORD.search(seg) and _LEAD_WORD.search(sentence):
                for m in _LEAD.finditer(seg):
                    n, u = number(m["n"]), m["u"]
                    if n is None or _overlaps(m, used):
                        continue
                    if (u == "日" and seg[:m.start()].rstrip().endswith("月")) or (u == "月" and "个" not in m[0]):
                        add("lead", m, None, note=t("This is a calendar date. Please give the days from order to shipment.",
                                                    "这是日期，请写明下单到出货的天数。"))
                        continue
                    if "工作" in u or "ing day" in u or "ness" in u:
                        n = math.ceil(n * 7 / 5)
                    elif u in ("周", "星期") or u.startswith("week"):
                        n *= 7
                    elif u == "月" or u.startswith("month"):
                        n *= 30
                    add("lead", m, n)
                for m in _VAGUE.finditer(seg):
                    add("lead", m, None, note=t("No number of days. Please give the days from order to shipment.",
                                                "没有天数，请写明下单到出货的天数。"))

            here = _choose(here, seg, a)
            loose_hedge |= not here and _hedged(seg, side)
            for c in here:
                c["stance"] = _stance(c, seg, a, side, asked, conditional)
                c["assent"] = assent
            found += here

            taken = used + [m.span() for m in _IGNORED_NUMBERS.finditer(seg)]
            dates += [(a + x, a + y) for x, y in taken]
            for m in re.finditer(r"\d+(?:[.,]\d+)*\s*(?:元|%|[a-z]{1,3}(?![a-z])|[寸只对件个天])?", seg):
                if not any(m.start() < e and m.end() > s for s, e in taken):
                    unplaced.append({"text": raw[a + m.start():a + m.end()].strip(), "start": a + m.start(), "end": a + m.end()})
            # "Unchanged" keeps what was agreed, so it is not a topic left open.
            if not _UNCHANGED.search(seg):
                topics = {k for k, rx in _TOPIC.items() if rx.search(seg)}
                if not here and not topics and _CHANGE.search(seg):
                    topics = {"other"}
                vague |= topics
        if loose_hedge:
            for c in found:
                if c["stance"] == "firm":
                    c["stance"] = "hedged"
        claims += found

    firm: dict[str, set] = {}
    for c in claims:
        if c["stance"] == "firm" and c["delta"] is None:
            firm.setdefault(c["field"], set()).add(c["value"])
    for c in claims:
        if c["stance"] == "firm" and c["delta"] is None and any(not _same(c["value"], v) for v in firm[c["field"]]):
            c["mixed"] = True
    out = []
    for c in claims:
        if c.pop("mixed", False):
            c |= {"stance": "unclear", "value": None, "note": t("This message gives more than one value. Please say which one counts.",
                                                               "这条消息里有不止一个数值，请写明以哪个为准。")}
        a, b = c.pop("seg")
        if c["stance"] != "firm":
            # A refusal, a maybe or a question is an answer of its own; its words are not left over.
            answered.append((a, b))
        c["quote"] = raw[a:b].strip()
        c["id"] = f"{msg['id']}:{c['field']}:{c['start']}"
        c |= {"msg": msg["id"], "side": side, "source": "rules"}
        out.append(c)
    seen = {c["field"] for c in out}
    if "finish" in seen:
        # "Plating" next to a named finish is about the finish.
        vague.discard("thickness")
    mentions = sorted(vague - seen)
    understood = answered + dates
    return {"claims": out, "events": _events(text, side, [c["start"] for c in out]), "unplaced": unplaced, "mentions": mentions, "understood": understood}


_NUMERIC = {"thickness", "stone_size", "length", "extender", "weight", "capacity", "price", "moq", "lead"}
_GOLDS = {"gold18_plated", "gold14_plated", "gold24_plated", "rose18_plated", "rose14_plated", "gold14_filled",
          "gold18_filled"}


def _overlaps(m: re.Match, spans) -> bool:
    return any(m.start() < e and m.end() > s for s, e in spans)


def _same(a, b) -> bool:
    """16 in and 406 mm are one length written twice."""
    if isinstance(a, float | int) and isinstance(b, float | int):
        return abs(a - b) <= 0.01 * max(a, b)
    return a == b


def _choose(here: list[dict], seg: str, a: int) -> list[dict]:
    """From "changed from 1 to 0.5" keep 0.5; from "pearl or shell" keep neither."""
    if (rep := _REPLACES.search(seg)) and any(c["start"] - a >= rep.end() for c in here):
        here = [c for c in here if c["start"] - a >= rep.end()
                or not any(d["field"] == c["field"] and d["start"] - a >= rep.end() for d in here)]
    if ins := _INSTEAD.search(seg):
        here = [c for c in here if c["start"] - a < ins.end()]
    if (past := _PAST.search(seg)) and not re.search(r"按|照|as per|same as", seg):
        here = [c for c in here if c["start"] - a < past.start()]
    if means := re.search(r"就是|等于|=", seg):
        here = [c for c in here if c["value"] is not None or c["start"] - a >= means.end()
                or not any(d["field"] == c["field"] and d["start"] - a >= means.end() for d in here)]
    values: dict[str, set] = {}
    for c in here:
        if c["delta"] is None:
            values.setdefault(c["field"], set()).add(c["value"])
    for c in here:
        if c["delta"] is None and any(not _same(c["value"], v) for v in values[c["field"]]):
            c["note"] = c["note"] or (
                t("Two choices, no decision. Please say which one.", "给了两个选择，没有定，请写明是哪个。") if _OR.search(seg)
                else t("Two different values in one phrase. Please say which one counts.", "同一句里有两个数值，请写明以哪个为准。"))
    for c in here:
        if c["note"]:
            c["value"] = c["delta"] = None
    return here


@lru_cache(maxsize=256)
def _bound(seg: str) -> str | None:
    return "min" if _MIN.search(seg) else "max" if _MAX.search(seg) else None


@lru_cache(maxsize=256)
def _refuses(seg: str) -> bool:
    return bool(_REFUSED.search(_HARMLESS.sub(lambda m: "·" * len(m[0]), seg)))


@lru_cache(maxsize=256)
def _hedged(seg: str, side: str) -> bool:
    return bool(_HEDGE.search(seg) or (side == "factory" and _HEDGE_FACTORY.search(seg)))


def _stance(c: dict, seg: str, a: int, side: str, asked: bool, conditional: bool) -> str:
    if c["field"] in _NUMERIC:
        c["bound"] = _bound(seg)
        if c["field"] in ("price", "moq", "lead"):
            c["bound"] = None
    if asked:
        return "question"
    if _refuses(seg):
        # "Only 0.5" after "not 1" is a statement; the refusal sits in its own segment.
        return "refused"
    if c["note"]:
        return "unclear"
    if conditional:
        return "conditional"
    return "hedged" if _hedged(seg, side) else "firm"


def _events(text: str, side: str, values: list[int]) -> list[dict]:
    out = []
    for s0, s1, _ in _segments(text):
        s = text[s0:s1]
        versions = [int(m[1]) if m[1] else int(number(m[2]) or 0) for m in _VERSION.finditer(s)]
        if side == "client":
            if _REJECT.search(s):
                if not versions and not _SAMPLE_WORD.search(s) and any(s0 <= v < s1 for v in values):
                    continue  # one value was turned down, not the sample
                out += [{"type": "rejection", "version": v} for v in versions or [None]]
            elif _APPROVE.search(s) and not (_QUESTION.search(s) or _NOT_YET.search(s) or _IF.search(s)) and (
                    versions or _SAMPLE_WORD.search(s) or _BARE_APPROVAL.search(s)):
                out += [{"type": "approval", "version": v} for v in versions or [None]]
        if side == "factory":
            if versions and _SENT.search(s) and not _QUESTION.search(s):
                out += [{"type": "sample", "version": v} for v in versions[-1:]]
            if _REFERENCE.search(s):
                out.append({"type": "reference", "version": None})
    return out
