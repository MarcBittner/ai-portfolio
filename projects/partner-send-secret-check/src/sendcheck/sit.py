"""Our own small reading of a sensitive information type rule package. It is not Microsoft's engine."""

import re
from pathlib import Path
from xml.etree import ElementTree as ET

PACKAGE = Path(__file__).parent / "data" / "rule_package.xml"
NS = "{http://schemas.microsoft.com/office/2011/mce}"


def _keyword(node):
    parts = []
    for group in node.findall(NS + "Group"):
        for term in group.findall(NS + "Term"):
            word = re.escape(term.text)
            if group.get("matchStyle") == "word":
                word = rf"(?<![\w-]){word}(?![\w-])"
            parts.append(word)
    return re.compile("|".join(parts), re.IGNORECASE)


def load(path=PACKAGE):
    rules = ET.parse(path).getroot().find(NS + "Rules")
    elements = {n.get("id"): re.compile(n.text) for n in rules.findall(NS + "Regex")}
    elements.update({n.get("id"): _keyword(n) for n in rules.findall(NS + "Keyword")})
    names = {r.get("idRef"): r.find(NS + "Name").text for r in rules.find(NS + "LocalizedStrings")}
    entities = {}
    for entity in rules.findall(NS + "Entity"):
        patterns = [(int(p.get("confidenceLevel")), p.find(NS + "IdMatch").get("idRef"),
                     [m.get("idRef") for m in p.findall(NS + "Match")]) for p in entity.findall(NS + "Pattern")]
        entities[names[entity.get("id")]] = {"proximity": int(entity.get("patternsProximity")), "patterns": patterns}
    return elements, entities


def evaluate(text, name, package=None):
    """Matches of one type: the main element, with every supporting element inside the window around it."""
    elements, entities = package or load()
    entity = entities[name]
    reach, found = entity["proximity"], []
    for confidence, main, support in entity["patterns"]:
        hits = {s: list(elements[s].finditer(text)) for s in support}
        for m in elements[main].finditer(text):
            low, high = m.start() - reach, m.end() + reach
            near = [next((h for h in hits[s] if h.start() >= low and h.end() <= high), None) for s in support]
            if all(near):
                closest = [min((h for h in hits[s] if h.start() >= low and h.end() <= high),
                               key=lambda h: abs(h.start() - m.start())) for s in support]
                found.append({"start": m.start(), "end": m.end(), "value": m.group(), "confidence": confidence,
                              "support": dict(zip(support, closest))})
    return found
