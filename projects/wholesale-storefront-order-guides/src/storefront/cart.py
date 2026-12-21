from dataclasses import dataclass, field

from .catalog import BY_SKU

MIN_ORDER_CENTS = 15000
SMALL_ORDER_FEE_CENTS = 1500
VOLUME_AT = 5
VOLUME_PCT = 8
CATEGORY_SPEND_CENTS = 30000
CATEGORY_BONUS_CENTS = 2500


@dataclass
class Line:
    sku: str
    qty: int
    name: str = ""
    unit_cents: int = 0
    gross_cents: int = 0
    discounts: list[dict] = field(default_factory=list)

    def net_cents(self) -> int:
        return self.gross_cents - sum(d["cents"] for d in self.discounts)


def price(lines: list[dict], promo_code: str = "") -> dict:
    priced: list[Line] = []
    for raw in lines:
        item = BY_SKU.get(raw.get("sku", ""))
        qty = int(raw.get("qty", 0))
        if item is None or qty <= 0:
            continue
        ln = Line(item.sku, qty, item.name, item.case_cents, item.case_cents * qty)
        if qty >= VOLUME_AT:
            ln.discounts.append({"rule": f"{VOLUME_PCT}% off {VOLUME_AT}+ cases of one item",
                                 "cents": ln.gross_cents * VOLUME_PCT // 100})
        priced.append(ln)

    by_cat: dict[str, int] = {}
    for ln in priced:
        by_cat[BY_SKU[ln.sku].category] = by_cat.get(BY_SKU[ln.sku].category, 0) + ln.net_cents()
    rule = f"${CATEGORY_BONUS_CENTS // 100} off {{}} spend over ${CATEGORY_SPEND_CENTS // 100}"
    bonuses = [{"rule": rule.format(c), "cents": CATEGORY_BONUS_CENTS, "category": c}
               for c, v in sorted(by_cat.items()) if v >= CATEGORY_SPEND_CENTS]

    promo = []
    if promo_code.strip().upper() == "WELCOME5" and priced:
        subtotal = sum(ln.net_cents() for ln in priced)
        promo.append({"rule": "WELCOME5: 5% off the order", "cents": subtotal * 5 // 100})

    merch = sum(ln.net_cents() for ln in priced)
    discounts = sum(b["cents"] for b in bonuses) + sum(p["cents"] for p in promo)
    after = merch - discounts
    fee = SMALL_ORDER_FEE_CENTS if priced and after < MIN_ORDER_CENTS else 0
    return {
        "lines": [{"sku": ln.sku, "name": ln.name, "qty": ln.qty, "unit_cents": ln.unit_cents,
                   "gross_cents": ln.gross_cents, "discounts": ln.discounts,
                   "net_cents": ln.net_cents()} for ln in priced],
        "order_discounts": bonuses + promo,
        "fee_cents": fee,
        "fee_note": f"small-order fee under ${MIN_ORDER_CENTS // 100}" if fee else "",
        "total_cents": after + fee,
    }
