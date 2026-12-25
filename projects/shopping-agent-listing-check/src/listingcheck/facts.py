"""Reads the facts that matter for a purchase out of a Chinese product listing, each with the line it stands on.

When two lines disagree, the weaker promise counts. What the listing does not say stays unknown: it is never guessed.
"""
import math
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any


@dataclass
class Fact:
    state: str  # yes, no or unknown
    note: str
    value: Any = None
    quotes: list[dict] = field(default_factory=list)


NUMBER = r"(?<!\d)(\d+(?:\.\d+)?)"
GONE = r"无货|缺货|售罄|卖完|断码"
MOST_YUAN = 1e9  # a longer number is a slip, and must stay a number that fits in an answer
NOT_DRY = "(?:不是|不能|不太|不算|不具备?|不|非|没有|无|未)"
DOWN = "(?:[白灰]?鸭绒|白?鹅绒|羽绒(?!棉)|羽毛|含绒量|绒子含量)"
NO_DOWN = f"(?:不含|不带|没有|无|非|不是)(?:任何)?{DOWN}(?:[、和或及与]+{DOWN})*"
COLOURS = {"black": "黑", "white": "白", "red": "红", "blue": "蓝", "navy": "藏青", "green": "绿", "yellow": "黄",
           "pink": "粉", "grey": "灰", "purple": "紫", "orange": "橙", "beige": "米"}


class Listing:
    def __init__(self, text: str):
        full = str.maketrans("：，；（）～￥０１２３４５６７８９", ":,;()~¥0123456789")
        # The comma in ¥1,229 belongs to the number. A Chinese comma, or one before the next size, does not.
        whole = [re.sub(r"[¥￥]\s*\d{1,3}(?:,\d{3})+(?!\d|\s*(?:码|cm))", lambda m: m[0].replace(",", ""), raw.strip())
                 for raw in text.splitlines()]
        self.lines = [(n, raw.strip(), line.translate(full))
                      for n, (raw, line) in enumerate(zip(text.splitlines(), whole), 1) if raw.strip()]

    def find(self, pattern: str) -> list[tuple[dict, re.Match]]:
        return [({"line": n, "text": raw}, m) for n, raw, plain in self.lines for m in re.finditer(pattern, plain)]


def quotes(hits) -> list[dict]:
    seen: list[dict] = []
    for q, _ in hits:
        if q not in seen:
            seen.append(q)
    return seen[:3]


def amount(digits: str) -> float:
    return min(float(digits), MOST_YUAN)


def waterproof(x: Listing) -> Fact:
    # "不是防泼水" is how a seller answers the question this app asks. It is not a no.
    weak = [(q, m) for q, m in x.find(r"(不是)?防?泼水|拒水|防小雨|" + NOT_DRY + "防水") if not m[1]]
    # A waterproof zip or pocket says nothing about the jacket.
    strong = [(q, m) for q, m in x.find(f"({NOT_DRY})?防水(?!拉链|口袋|袋|贴)") if not m[1]]
    if weak:
        note = "防泼水 is water repellent: it holds off a splash, not rain." if any("泼水" in m[0] for _, m in weak) else "The seller says it is not waterproof."
        if strong:
            note += " Another line says waterproof. The weaker promise counts."
        return Fact("no", note, quotes=quotes(weak + strong))
    if strong:
        rating = x.find(r"防水指数\D{0,4}(\d{3,6})")
        return Fact("yes", f"防水 is waterproof{f', rated {rating[0][1][1]} mm' if rating else ', without a rating'}.",
                    quotes=quotes(rating or strong))
    return Fact("unknown", "The listing does not say whether it is waterproof.")


def no_down(x: Listing) -> Fact:
    down = [(q, m) for q, m in x.find(f"{NO_DOWN}|({DOWN})") if m[1]]
    if down:
        return Fact("no", "The filling is down.", quotes=quotes(down))
    like_down = x.find("羽绒棉")
    if like_down:
        return Fact("yes", "羽绒棉 is a synthetic made to feel like down. There is no down in it.", quotes=quotes(like_down))
    free = x.find(NO_DOWN + r"|无填充|填充物?:?\s*(?:聚酯|涤纶|棉|无)|丝绵|不加绒")
    if free:
        return Fact("yes", "The listing names a filling without down, or none.", quotes=quotes(free))
    return Fact("unknown", "The listing does not say what it is filled with.")


def size(x: Listing, height: float, weight: float | None) -> Fact:
    rows = []
    for q, m in x.find(r"^(?:尺码:?)?\s*(\d{2,3})\s*(?:码|cm)(?!.*起).*?¥\s*" + NUMBER + ".*$"):
        line = m[0]
        tall = re.search(r"身高\D{0,3}" + NUMBER + r"\s*[-~至到]\s*" + NUMBER, line)
        heavy = re.search(r"体重\D{0,3}" + NUMBER + r"\s*[-~至到]\s*" + NUMBER + r"\s*(斤|kg|公斤|千克)", line, re.IGNORECASE)
        unit = 0.5 if heavy and heavy[3] == "斤" else 1
        rows.append({"size": m[1], "price": amount(m[2]), "tallest": float(tall[2]) if tall else float(m[1]),
                     "shortest": float(tall[1]) if tall else float(m[1]) - 10,
                     "heaviest": float(heavy[2]) * unit if heavy else math.inf, "quote": q,
                     "gone": bool(re.search(GONE, line)), "jin": unit == 0.5})
    if not rows:
        return Fact("unknown", "The listing gives no price for a single size.")
    rows.sort(key=lambda r: r["tallest"])
    by_height = next((r for r in rows if height <= r["tallest"]), None)
    if by_height and height < by_height["shortest"]:
        return Fact("no", f"No size is made for {height:g} cm. Size {by_height['size']} starts at {by_height['shortest']:g} cm.",
                    quotes=[by_height["quote"]])
    at = next((i for i, r in enumerate(rows) if height <= r["tallest"] and (weight or 0) <= r["heaviest"]), None)
    if at is None:
        return Fact("no", f"No size reaches {height:g} cm" + (f" and {weight:g} kg." if weight else "."), quotes=[rows[-1]["quote"]])
    why = f"Size {rows[at]['size']} is the smallest that fits"
    if weight and rows[at]["jin"]:
        why += f". Weights are in 斤, half a kilo each, so {weight:g} kg is {weight * 2:g} 斤"
    used = [rows[at]["quote"]]
    small = x.find(r"偏小|(?:选|拍)大一码")
    if small:
        used += quotes(small)
        at += 1
        if at == len(rows):
            return Fact("no", why + ". It runs small and there is no size above.", quotes=used)
        why += f". It runs small, so take size {rows[at]['size']}"
        used.insert(0, rows[at]["quote"])
    row = rows[at]
    size_lines = [r["quote"]["line"] for r in rows]
    elsewhere = [(q, m) for q, m in x.find(rf"^(?=.*(?:{GONE})).*(?<!\d){row['size']}(?!\d)") if q["line"] not in size_lines]
    if row["gone"] or elsewhere:
        return Fact("no", f"Size {row['size']} is needed and sold out.", quotes=used + quotes(elsewhere))
    return Fact("yes", why + ".", {"size": row["size"], "price": row["price"]}, used)


def coupon(x: Listing, price: float) -> Fact:
    hits = x.find(r"满\s*" + NUMBER + r"\s*(?:元)?\s*减\s*" + NUMBER)
    good = [(float(m[2]), q) for q, m in hits if price >= float(m[1]) and price > float(m[2])]
    if good:
        off, q = max(good, key=lambda g: g[0])
        return Fact("yes", f"Coupon of ¥{off:g} applies to one piece.", off, [q])
    if hits or x.find(r"满\s*\d+\s*件"):
        return Fact("no", "The discount needs a larger order.", 0, quotes(hits or x.find(r"满\s*\d+\s*件")))
    return Fact("unknown", "No discount.", 0)


def shipping(x: Listing) -> Fact:
    abroad = r"(?:美国|海外|国际|跨境|境外)"
    to = r"(?:寄|发)(?:到|往)?美国"
    fee = [hit for pattern in (
        abroad + r"[^,;。\d]{0,8}运?费?[^,;。\d]{0,4}¥\s*" + NUMBER,
        abroad + r"[^,;。\d]{0,4}运费[^,;。\d]{0,4}" + NUMBER + r"\s*元",
        to + r"[^,;。¥]{0,10}¥\s*" + NUMBER,
        to + r"[^,;。\d]{0,6}" + NUMBER + r"\s*元",
        to + r"[^,;。\d]{0,4}[运邮]费[^,;。\d]{0,3}" + NUMBER + r"(?![\d.]|\s*[-~至到天])",
    ) for hit in x.find(pattern)]
    if any(re.match(r"[\d.]*\s*元?\s*起", m.string[m.end():]) for _, m in fee):
        return Fact("unknown", "起 means from: the listing gives only the lowest shipping fee to the US.", quotes=quotes(fee))
    if fee:
        most = max(amount(m[1]) for _, m in fee)
        return Fact("yes", f"Shipping to the US costs ¥{most:g}.", most, quotes(fee))
    free = x.find(r"(?:国际|全球|海外|美国)(?:直邮)?包邮|包邮(?:到|至)(?:美国|海外)")
    if any(re.search(r"满\s*\d|除外|除美国|不含美国", m.string) for _, m in free):
        return Fact("unknown", "Free shipping abroad comes with a condition. The fee for this order is not given.", quotes=quotes(free))
    if free:
        return Fact("yes", "Free shipping to the US.", 0, quotes(free))
    inland = x.find("(?<!不)包邮")
    if inland:
        return Fact("unknown", "包邮 alone means free inside mainland China. The fee to the US is not given.", quotes=quotes(inland))
    return Fact("unknown", "The listing gives no shipping fee to the US.", quotes=quotes(x.find("运费")))


def arrival(x: Listing, today: date) -> Fact:
    ready, used = [], []
    for q, m in x.find(r"(?<!\d)(\d{1,4})\s*(小时|个?工作日|天)\s*之?内?\s*(?:陆续)?(?:发货|发出)"):
        n = int(m[1])
        if n > 1000:
            continue
        if m[2] == "小时":
            day = today + timedelta(days=math.ceil(n / 24))
        elif m[2] == "天":
            day = today + timedelta(days=n)
        else:
            day = today
            while n:
                day += timedelta(days=1)
                n -= day.weekday() < 5
        ready.append(day)
        used.append(q)
    for q, _ in x.find(r"(?:当天|当日|今日)(?:发货|发出)"):
        ready.append(today)
        used.append(q)
    for q, m in x.find(r"(\d{1,2})月(\d{1,2})[日号][^,;。\d]{0,4}(?:发货|发出)"):
        try:
            day = date(today.year, int(m[1]), int(m[2]))
        except ValueError:
            continue
        ready.append(day if day >= today else day.replace(year=today.year + 1, day=min(day.day, 28)))
        used.append(q)
    way = x.find(r"(?:运输|物流|专线|直邮|快递|空运|海运)[^,;。\d]{0,8}(?:\d{1,3}\s*[-~至到]\s*)?(\d{1,3})\s*(个?工作日|天)")
    if not ready or not way:
        what = "when it ships" if not ready else "how long it travels"
        return Fact("unknown", f"The listing does not say {what}.", quotes=used + quotes(way))
    slowest = max((math.ceil(int(m[1]) * 7 / 5) if "工作日" in m[2] else int(m[1])) for _, m in way)
    leaves = max(ready)
    day = leaves + timedelta(days=slowest)
    note = f"Leaves by {leaves:%B} {leaves.day}, then up to {slowest} days on the way: {day:%B} {day.day} at the latest."
    if x.find("预售"):
        note = "预售 is a pre-sale. " + note
    return Fact("yes", note, day, quotes([(q, None) for q in used] + way))


def returns(x: Listing) -> Fact:
    no = x.find(r"不支持[^,;。]{0,4}[7七]天|不退不换|概不退|(?:不(?:支持|接受|可|能|予|给|提供)?|无法|拒绝)(?:无理由)?退(?:换|货)")
    if no:
        return Fact("no", "The listing says it cannot be returned, at least in one case.", quotes=quotes(no))
    yes = x.find(r"[7七]天无理由|支持退(?:换|货)|可退换")
    if yes and x.find("(?:退|无理由).*(?:除外|仅限|部分)"):
        return Fact("unknown", "Returns are promised with an exception. Ask whether it covers the US.", quotes=quotes(yes))
    if yes:
        return Fact("yes", "Return within 7 days without a reason.", quotes=quotes(yes))
    return Fact("unknown", "The listing does not say whether it can go back.")


def tax(x: Listing) -> Fact:
    if x.find(r"不包税|不含税|税费自理|关税自理"):
        return Fact("no", "The buyer pays duty.", False, quotes(x.find(r"不包税|不含税|税费自理|关税自理")))
    if x.find("包税|含税"):
        return Fact("yes", "Duty is included.", True, quotes(x.find("包税|含税")))
    return Fact("unknown", "Duty is not mentioned, so it is added.", False)


def colours(x: Listing) -> Fact:
    rows = x.find(r"颜色[^:]{0,3}:(.+)$")
    here = [part for _, m in rows if not re.search(rf"[均都全].*(?:{GONE})", m[1])
            for part in re.split(r"[、,/;\s]+", m[1]) if not re.search(GONE, part)]
    found = [name for name, zh in COLOURS.items() if any(zh in part for part in here)]
    if not found:
        return Fact("unknown", "The listing names no color that can be ordered.", quotes=quotes(rows))
    return Fact("yes", f"Comes in {', '.join(found)}.", found, quotes(rows))


def read(text: str, height: float, weight: float | None, today: date) -> dict[str, Fact]:
    x = Listing(text)
    fit = size(x, height, weight)
    price = fit.value["price"] if fit.value else 0
    return {"waterproof": waterproof(x), "no_down": no_down(x), "size": fit, "colours": colours(x),
            "coupon": coupon(x, price), "shipping": shipping(x), "tax": tax(x), "arrival": arrival(x, today), "returns": returns(x)}
