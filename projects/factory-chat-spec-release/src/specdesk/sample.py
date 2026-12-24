"""Invented items and conversations."""
from .fields import t


def _talk(*lines) -> list[dict]:
    return [{"id": f"m{i}", "side": s, "date": d, "text": x, "tr": tr} for i, (s, d, x, tr) in enumerate(lines, 1)]


def _reply(side, date, text, tr) -> dict:
    return {"side": side, "date": date, "text": text, "tr": tr}


def items() -> list[dict]:
    jewellery = ["material", "finish", "thickness", "stone", "nickel_free", "price", "moq", "lead"]
    return [
        {"sku": "NK-2041", "name": t("Crescent pendant necklace", "月牙吊坠项链"), "unit": "piece", "qty": 1200,
         "max_price": 22.5, "max_lead": 50, "required": [*jewellery, "length", "extender"], "decisions": [],
         "erp": {"version": 7, "record": {
             "MATERIAL": "silver925", "FINISH": "gold18_plated", "PLATE_UM": 0.3, "STONE": "cz", "LEN_MM": 406.4,
             "EXT_MM": 50.8, "NICKEL_FREE": "yes", "COST_CNY": 21.5, "MOQ": 500, "LEAD_DAYS": 45, "SAMPLE_REV": 1}},
         "messages": _talk(
             ("client", "2026-11-24", ("Crescent necklace: 925 silver, 18K gold plated, plating 1 micron. 16 inch chain with a "
              "2 inch extender. Cubic zirconia, nickel free. We need 1,200 pcs."),
              "月牙项链：925银，镀18K金，镀层1微米。16英寸链，加2英寸延长链。锆石，无镍。需要1,200件。"),
             ("factory", "2026-11-26", "收到。单价21.5元/件，起订量500件，大货交期45天。",
              "Received. Unit price ¥21.50 per piece, minimum order 500 pieces, bulk lead time 45 days."),
             ("factory", "2026-12-02", "V1样品已寄出，镀层0.3微米。", "V1 sample sent, plating 0.3 micron."),
             ("client", "2026-12-04", "V1 is not approved, the gold is too pale. Please go back to 1 micron.",
              "V1不通过，金色太浅。请改回1微米。"),
             ("factory", "2026-12-08", "V2样品已寄出：925银，镀18K金，镀层1微米，链长16寸+2寸延长链，锆石，无镍。",
              ("V2 sample sent: 925 silver, 18K gold plated, plating 1 micron, chain 16 in + 2 in extender, cubic zirconia, "
              "nickel free.")),
             ("client", "2026-12-10", "Sample V2 is approved. The colour is right now.", "V2样品通过，颜色对了。"),
             ("us", "2026-12-11", "客人已批准V2样品，请安排大货。", "The client has approved sample V2, please arrange bulk."),
             ("factory", "2026-12-14", "好的，大货在排了。金价涨了，镀层改为0.5微米，看不出区别，单价不变。",
              ("OK, bulk is being scheduled. Gold went up, so plating is changed to 0.5 micron. You cannot see the "
              "difference, and the unit price stays the same."))),
         "replies": {
             "factory": [
                 _reply("factory", "2026-12-15", "没问题，应该可以做到1微米，请放心。", "No problem, we should be able to do 1 micron, "
                        "please don't worry."),
                 _reply("factory", "2026-12-16", "确认镀层1微米，但是单价要加1.5元。",
                        "Confirmed: plating 1 micron, but the unit price must go up by ¥1.50.")],
             "client": [_reply("client", "2026-12-15", "0.5 micron is fine for this style.", "这款0.5微米可以。")]}},
        {"sku": "ER-1187", "name": t("Pearl stud earrings", "珍珠耳钉"), "unit": "pair", "qty": 800,
         "max_price": 18, "max_lead": 40, "required": [*jewellery, "stone_size"], "decisions": [],
         "erp": {"version": 3, "record": {
             "MATERIAL": "silver925", "FINISH": "gold18_plated", "PLATE_UM": 1, "STONE": "freshwater_pearl", "STONE_MM": 6,
             "NICKEL_FREE": "yes", "COST_CNY": 8.6, "MOQ": 500, "LEAD_DAYS": 35, "SAMPLE_REV": 1}},
         "messages": _talk(
             ("client", "2026-12-01", ("Pearl studs: 925 silver, 18K gold plated, plating 1 micron, 6 mm freshwater pearl, nickel "
              "free. 800 pairs."), "珍珠耳钉：925银，镀18K金，镀层1微米，6毫米淡水珍珠，无镍。800对。"),
             ("factory", "2026-12-07", "V1样品已寄出：925银，淡水珍珠6毫米，镀18K金1U，无镍。单价8.6元/只，起订量1000只，大货交期35天。",
              ("V1 sample sent: 925 silver, freshwater pearl 6 mm, 18K gold plated 1U, nickel free. ¥8.60 per single earring, "
              "minimum 1,000 singles, bulk lead time 35 days.")),
             ("client", "2026-12-11", "V1 sample approved, the pearls look lovely.", "V1样品通过，珍珠很漂亮。"),
             ("factory", "2026-12-15", "淡水珍珠缺货，大货用贝珠代替，颜色一样。",
              "Freshwater pearl is out of stock. We will use shell pearl for bulk instead, same colour.")),
         "replies": {
             "factory": [
                 _reply("factory", "2026-12-16", "1U就是1麦。淡水珍珠可以等货，交期要42天。",
                        "1U is one micro-inch. We can wait for freshwater pearl, lead time will be 42 days."),
                 _reply("factory", "2026-12-17", "可以做1微米，每只加1.2元。", "We can do 1 micron, ¥1.20 more per single earring.")],
             "client": [_reply("client", "2026-12-16", "Shell pearl is not what we approved. Please keep freshwater pearl.",
                               "贝珠不是我们批准的，请保持淡水珍珠。")]}},
        {"sku": "TB-0500", "name": t("Insulated tumbler", "保温杯"), "unit": "piece", "qty": 3000,
         "max_price": 32, "max_lead": 45, "required": ["material", "finish", "capacity", "weight", "price", "moq", "lead"],
         "decisions": [],
         "erp": {"version": 2, "record": {"MATERIAL": "steel304", "FINISH": "powder", "CAP_ML": 500, "WEIGHT_G": 312,
                                          "COST_CNY": 29.8, "MOQ": 2000, "LEAD_DAYS": 40}},
         "messages": _talk(
             ("client", "2026-12-02", "Tumbler: 500 ml, 316L stainless steel, powder coated.", "保温杯：500毫升，316L不锈钢，喷塑。"),
             ("factory", "2026-12-09", "V1样品已寄出：316L不锈钢，喷塑，容量500毫升，重量312克。单价29.8元/件，起订量2000件，大货交期40天。",
              ("V1 sample sent: 316L stainless steel, powder coated, capacity 500 ml, weight 312 g. ¥29.80 per piece, minimum "
              "2,000 pieces, bulk lead time 40 days.")),
             ("client", "2026-12-12", "V1 is approved.", "V1通过。")),
         "replies": {
             "factory": [_reply("factory", "2026-12-18", "316L缺货，这批先用304不锈钢。",
                                "316L is out of stock, this batch will use 304 stainless steel.")],
             "client": []}},
    ]
