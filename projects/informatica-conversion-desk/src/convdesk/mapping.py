"""Read a mapping export and name the conversion pattern it belongs to."""
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from . import expr

PATTERNS = {
    "staging": "Staging load with field cleanup",
    "lookup": "Reference lookup enrichment",
    "latest": "Latest record per key",
    "rollup": "Filtered rollup",
    "upsert": "Dimension insert or update",
    "drafted": "Function outside the library (model drafts it)",
    "custom": "Hand conversion (custom code)",
}
KNOWN = {"Expression", "Lookup Procedure", "Sorter", "Aggregator", "Filter", "Update Strategy"}


@dataclass
class Mapping:
    name: str
    source: str
    columns: list
    target: str
    steps: list
    pattern: str
    outside: list


def read(xml: str) -> Mapping:
    if len(xml) > 20000:
        raise ValueError("export too large for the demo (20,000 characters)")
    if "<!ENTITY" in xml.upper() or "<!DOCTYPE" in xml.upper():
        raise ValueError("remove the DOCTYPE and entity declarations")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as ex:
        raise ValueError(f"not well-formed XML: {ex}") from None
    source, mapping, target = root.find(".//SOURCE"), root.find(".//MAPPING"), root.find(".//TARGET")
    if source is None or mapping is None or target is None:
        raise ValueError("the export needs SOURCE, MAPPING and TARGET elements")
    steps = []
    for t in mapping.findall("TRANSFORMATION"):
        cfg = {a.get("NAME"): a.get("VALUE", "") for a in t.findall("TABLEATTRIBUTE")}
        cfg["ports"] = [(f.get("NAME", ""), f.get("EXPRESSION", "")) for f in t.findall("TRANSFORMFIELD")]
        steps.append((t.get("TYPE", ""), cfg))
    names = [source.get("NAME", ""), target.get("NAME", "")]
    names += [f.get("NAME", "") for f in source.findall("SOURCEFIELD")]
    names += [p for _, c in steps for p, _ in c["ports"]]
    if not all(re.fullmatch(r"[A-Za-z_]\w{0,60}", n) for n in names):
        raise ValueError("table, field and port names must be plain identifiers")
    if not 1 <= len(steps) <= 8:
        raise ValueError("the demo reads 1 to 8 transformations")
    kinds = [k for k, _ in steps]
    outside = []
    for kind, cfg in steps:
        if kind == "Aggregator":
            continue
        for _, text in cfg["ports"]:
            try:
                expr.parse(text)
            except expr.Unsupported as ex:
                outside.append(str(ex))
    if set(kinds) - KNOWN:
        pattern = "custom"
    elif outside:
        pattern = "drafted"
    elif "Update Strategy" in kinds:
        pattern = "upsert"
    elif "Aggregator" in kinds:
        pattern = "latest" if "Sorter" in kinds else "rollup"
    elif "Lookup Procedure" in kinds:
        pattern = "lookup"
    else:
        pattern = "staging"
    return Mapping(mapping.get("NAME", ""), names[0], [f.get("NAME") for f in source.findall("SOURCEFIELD")],
                   names[1], steps, pattern, outside)
