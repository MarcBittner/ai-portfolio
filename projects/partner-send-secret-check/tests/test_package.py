"""The rule package is checked against the schema printed on Microsoft's page (rule_package.xsd).

https://learn.microsoft.com/en-us/purview/sit-create-a-custom-sensitive-information-type-in-scc-powershell
"""

import re
from pathlib import Path
from xml.etree import ElementTree as ET

from lxml import etree

from sendcheck.sit import NS, PACKAGE


def test_package_passes_microsofts_schema():
    schema = etree.XMLSchema(etree.parse(Path(__file__).with_name("rule_package.xsd")))
    schema.assertValid(etree.parse(PACKAGE))


def test_structure_and_references():
    root = ET.parse(PACKAGE).getroot()
    assert root.tag == NS + "RulePackage"
    assert [c.tag.removeprefix(NS) for c in root] == ["RulePack", "Rules"]
    assert [c.tag.removeprefix(NS) for c in root[0]] == ["Version", "Publisher", "Details"]
    rules = root[1]
    ids = {n.get("id") for n in rules if n.tag in (NS + "Regex", NS + "Keyword")}
    resources = {r.get("idRef") for r in rules.find(NS + "LocalizedStrings")}
    guid = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}")
    for entity in rules.findall(NS + "Entity"):
        assert guid.fullmatch(entity.get("id")) and entity.get("id") in resources
        assert entity.get("patternsProximity") == "300"
        assert entity.get("recommendedConfidence") in ("65", "75", "85")
        for pattern in entity:
            assert {e.get("idRef") for e in pattern} <= ids


def test_expressions_use_only_what_both_engines_read_alike():
    for regex in ET.parse(PACKAGE).getroot().iter(NS + "Regex"):
        assert not re.search(r"\((?!\?[:!])", regex.text.replace(r"\(", "")), "no capturing or look-behind groups"
        assert not regex.text.startswith("(?=") and "*" not in regex.text
