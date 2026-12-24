"""A synthetic estate of PowerCenter-style mapping exports, built from a fixed seed."""
import random
from functools import lru_cache
from xml.sax.saxutils import quoteattr

SIZE = 1620
UPSERT_ACTION = "IIF(ISNULL(OLD_ID), 'INSERT', IIF(OLD_CITY || OLD_STATE != CITY || STATE, 'UPDATE', 'SKIP'))"
SHAPES = {
    "staging": {
        "source": ["ID", "FIRST_NAME", "MIDDLE_NAME", "LAST_NAME", "STATE"],
        "steps": [("Expression", {"ports": [("ID", "ID"), ("FULL_NAME", "FIRST_NAME || MIDDLE_NAME || LAST_NAME"),
                                            ("STATE_CODE", "UPPER(LTRIM(RTRIM(STATE)))")]})]},
    "lookup": {
        "source": ["ID", "PLAN_CODE", "AMOUNT"],
        "steps": [("Lookup Procedure", {"table": "REF_PLAN", "on": "PLAN_CODE", "returns": "PLAN_NAME",
                                        "order": "PLAN_NAME", "policy": "Use First Value"}),
                  ("Expression", {"ports": [("ID", "ID"), ("PLAN_NAME", "IIF(ISNULL(PLAN_NAME), 'UNMAPPED', PLAN_NAME)"),
                                            ("AMOUNT", "AMOUNT")]})]},
    "latest": {
        "source": ["ID", "STATUS", "CITY", "UPDATED_AT", "LOAD_SEQ"],
        "steps": [("Sorter", {"keys": "ID,UPDATED_AT,LOAD_SEQ"}),
                  ("Aggregator", {"group": "ID", "ports": [("STATUS", "STATUS"), ("CITY", "CITY"),
                                                           ("UPDATED_AT", "UPDATED_AT")]})]},
    "rollup": {
        "source": ["ID", "REGION", "CHANNEL", "AMOUNT"],
        "steps": [("Filter", {"condition": "AMOUNT > 0"}),
                  ("Expression", {"ports": [("REGION", "REGION"), ("WEB_AMOUNT", "IIF(CHANNEL = 'WEB', AMOUNT)"),
                                            ("AMOUNT", "AMOUNT")]}),
                  ("Aggregator", {"group": "REGION", "ports": [("ORDERS", "COUNT(AMOUNT)"), ("TOTAL", "SUM(AMOUNT)"),
                                                               ("AVG_WEB", "AVG(WEB_AMOUNT)")]})]},
    "upsert": {
        "source": ["ID", "CITY", "STATE"],
        "steps": [("Lookup Procedure", {"table": "DIM_ADDRESS", "on": "ID", "returns": "OLD_ID,OLD_CITY,OLD_STATE",
                                        "order": "OLD_CITY", "policy": "Use First Value"}),
                  ("Update Strategy", {"ports": [("ID", "ID"), ("CITY", "CITY"), ("STATE", "STATE"), (
                      "ACTION", UPSERT_ACTION)]})]},
    "drafted": {
        "source": ["ID", "PHONE"],
        "steps": [("Expression", {"ports": [("ID", "ID"), ("PHONE_DIGITS", "REPLACESTR(0, PHONE, '-', ' ', '')")]})]},
    "custom": {
        "source": ["ID", "PAYLOAD"],
        "steps": [("Custom Transformation", {"note": "Java transformation; logic lives outside the mapping"}),
                  ("Expression", {"ports": [("ID", "ID"), ("PAYLOAD", "PAYLOAD")]})]},
}
WEIGHTS = {"staging": 34, "lookup": 27, "latest": 13, "rollup": 11, "upsert": 8, "drafted": 5, "custom": 2}
DOMAINS = ["MEMBER", "ENROLLMENT", "VENDOR", "PAYMENT", "ASSET", "CASE", "GRANT", "SITE", "COURSE", "INVOICE"]
CONNECTIONS = ["SQL Server (on-premises)", "Azure SQL", "Flat file", "REST API", "MongoDB"]


def build_xml(name: str, shape: str, source: str) -> str:
    spec = SHAPES[shape]
    out = ["<POWERMART>", '<FOLDER NAME="DATA_ACQUISITION">', f"<SOURCE NAME={quoteattr(source)}>"]
    out += [f'  <SOURCEFIELD NAME="{c}"/>' for c in spec["source"]]
    out += ["</SOURCE>", f"<MAPPING NAME={quoteattr(name)}>"]
    for i, (kind, cfg) in enumerate(spec["steps"], 1):
        out.append(f'  <TRANSFORMATION NAME="T{i}" TYPE="{kind}">')
        for port, expression in cfg.get("ports", []):
            out.append(f'    <TRANSFORMFIELD NAME="{port}" EXPRESSION={quoteattr(expression)}/>')
        for key, value in cfg.items():
            if key != "ports":
                out.append(f'    <TABLEATTRIBUTE NAME="{key}" VALUE={quoteattr(value)}/>')
        out.append("  </TRANSFORMATION>")
    target = "TGT_" + name.split("_", 1)[1]
    out += ["</MAPPING>", f'<TARGET NAME="{target}"/>', "</FOLDER>", "</POWERMART>"]
    return "\n".join(out)


@lru_cache(maxsize=1)
def estate() -> tuple:
    rng = random.Random(7)
    shapes = rng.choices(list(WEIGHTS), weights=list(WEIGHTS.values()), k=SIZE)
    for i, forced in enumerate(["staging", "lookup", "latest", "rollup", "upsert", "drafted", "custom"]):
        shapes[i] = forced
    rows = []
    for i, shape in enumerate(shapes):
        domain = DOMAINS[rng.randrange(len(DOMAINS))] if i > 6 else DOMAINS[i]
        name = f"m_{domain}_{shape.upper()}_{i + 1:04d}"
        source = f"SRC_{domain}_{i + 1:04d}"
        rows.append({"name": name, "shape": shape, "source": source, "connection": rng.choice(CONNECTIONS),
                     "xml": build_xml(name, shape, source)})
    return tuple(rows)
