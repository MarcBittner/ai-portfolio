"""The item record: which fields exist, who may agree to them, and how a value is written in both languages."""

INCH = 25.4
MICRO_INCH = 0.0254


def t(en: str, zh: str) -> dict:
    return {"en": en, "zh": zh}


MATERIAL = {
    "silver925": t("925 silver", "925银"), "brass": t("brass", "黄铜"), "zinc": t("zinc alloy", "锌合金"),
    "steel316": t("316L stainless steel", "316L不锈钢"), "steel304": t("304 stainless steel", "304不锈钢"),
    "steel201": t("201 stainless steel", "201不锈钢"),
}
FINISH = {
    "gold18_plated": t("18K gold plated", "镀18K金"), "gold14_plated": t("14K gold plated", "镀14K金"),
    "gold24_plated": t("24K gold plated", "镀24K金"),
    "rose18_plated": t("18K rose gold plated", "镀18K玫瑰金"), "rose14_plated": t("14K rose gold plated", "镀14K玫瑰金"),
    "gold14_filled": t("14K gold filled", "14K包金"), "gold18_filled": t("18K gold filled", "18K包金"),
    "rhodium": t("rhodium plated", "镀铑"), "powder": t("powder coated", "喷塑"),
}
STONE = {
    "freshwater_pearl": t("freshwater pearl", "淡水珍珠"), "shell_pearl": t("shell pearl", "贝珠"),
    "glass_pearl": t("glass pearl", "玻璃珠"), "cz": t("cubic zirconia", "锆石"), "moissanite": t("moissanite", "莫桑石"),
}
NICKEL = {"yes": t("nickel free", "无镍"), "no": t("contains nickel", "含镍")}

# owner: who must agree to a change. rule: how the factory's value is held against the approved one.
FIELDS = {
    "material": {"label": t("Material", "材质"), "owner": "client", "kind": "enum", "options": MATERIAL, "erp": "MATERIAL"},
    "finish": {"label": t("Finish", "表面处理"), "owner": "client", "kind": "enum", "options": FINISH, "erp": "FINISH"},
    "thickness": {"label": t("Plating thickness", "镀层厚度"), "owner": "client", "kind": "number", "rule": "floor", "digits": 3,
                      "erp": "PLATE_UM"},
    "stone": {"label": t("Stone or pearl", "石料/珍珠"), "owner": "client", "kind": "enum", "options": STONE, "erp": "STONE"},
    "stone_size": {"label": t("Stone size", "石料尺寸"), "owner": "client", "kind": "number", "tol": 0.2, "digits": 1, "erp": "STONE_MM"},
    "length": {"label": t("Chain length", "链长"), "owner": "client", "kind": "number", "tol": 3.0, "digits": 1, "erp": "LEN_MM"},
    "extender": {"label": t("Extender chain", "延长链"), "owner": "client", "kind": "number", "tol": 3.0, "digits": 1, "erp": "EXT_MM"},
    "weight": {"label": t("Weight", "克重"), "owner": "client", "kind": "number", "pct": 0.05, "digits": 2, "erp": "WEIGHT_G"},
    "capacity": {"label": t("Capacity", "容量"), "owner": "client", "kind": "number", "pct": 0.02, "digits": 0, "erp": "CAP_ML"},
    "nickel_free": {"label": t("Nickel", "镍含量"), "owner": "client", "kind": "enum", "options": NICKEL, "erp": "NICKEL_FREE"},
    "price": {"label": t("Unit price", "单价"), "owner": "buyer", "kind": "number", "digits": 2, "erp": "COST_CNY", "limit": "max_price"},
    "moq": {"label": t("Minimum order", "起订量"), "owner": "buyer", "kind": "number", "digits": 0, "erp": "MOQ", "limit": "qty"},
    "lead": {"label": t("Bulk lead time", "大货交期"), "owner": "buyer", "kind": "number", "digits": 0, "erp": "LEAD_DAYS",
                 "limit": "max_lead"},
}
BY_ERP = {f["erp"]: k for k, f in FIELDS.items()}
UNIT = {"piece": t("pc", "件"), "pair": t("pair", "对")}
SIDE = {"client": t("client", "客户"), "factory": t("factory", "工厂"), "us": t("us", "我方")}


def trim(x: float, digits: int) -> str:
    s = f"{x:,.{digits}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def say(field: str, value, unit: str = "piece") -> dict:
    f = FIELDS[field]
    if f["kind"] == "enum":
        return f["options"][value]
    if field in ("length", "extender"):
        inches = trim(value / INCH, 1)
        return t(f"{inches} in ({trim(value, 0)} mm)", f"{inches}英寸（{trim(value, 0)}毫米）")
    if field == "price":
        return t(f"¥{value:,.2f} per {UNIT[unit]['en']}", f"{value:,.2f}元/{UNIT[unit]['zh']}")
    n = trim(value, f["digits"])
    en, zh = {
        "thickness": (" µm", "微米"), "stone_size": (" mm", "毫米"), "weight": (" g", "克"), "capacity": (" ml", "毫升"),
        "moq": (f" {UNIT[unit]['en']}" + ("" if n == "1" else "s"), UNIT[unit]["zh"]), "lead": (" days", "天"),
    }[field]
    return t(n + en, n + zh)


def fits(field: str, approved: dict, factory: dict) -> bool:
    """Does what the factory says it will make satisfy what was approved?"""
    f, a, v = FIELDS[field], approved["value"], factory["value"]
    if f["kind"] == "enum":
        return a == v
    if factory.get("bound") == "max":
        return False
    if approved.get("bound") == "max":
        return v <= a and factory.get("bound") is None
    slack = f.get("tol", abs(a) * f.get("pct", 0)) + 1e-6
    if approved.get("bound") == "min" or f.get("rule") == "floor":
        return v >= a - slack
    return factory.get("bound") is None and abs(v - a) <= slack


def same_in_erp(field: str, target, held) -> bool:
    if held is None:
        return False
    if FIELDS[field]["kind"] == "enum":
        return target == held
    return round(target, FIELDS[field]["digits"]) == round(held, FIELDS[field]["digits"])
