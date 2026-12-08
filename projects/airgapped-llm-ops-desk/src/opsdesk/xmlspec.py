"""XML part specifications: validated against an XSD before anything is stored.
DTDs and entities are refused outright, so an external-entity payload never gets parsed."""

from lxml import etree

from opsdesk.corpus import Doc

XSD = b"""<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="urn:desk:part:1"
           xmlns="urn:desk:part:1" elementFormDefault="qualified">
  <xs:element name="partSpec">
    <xs:complexType><xs:sequence>
      <xs:element name="partNumber"><xs:simpleType><xs:restriction base="xs:string">
        <xs:pattern value="[A-Z]{2}-[0-9]{4}"/></xs:restriction></xs:simpleType></xs:element>
      <xs:element name="name"><xs:simpleType><xs:restriction base="xs:string">
        <xs:maxLength value="80"/></xs:restriction></xs:simpleType></xs:element>
      <xs:element name="project"><xs:simpleType><xs:restriction base="xs:string">
        <xs:enumeration value="alpha"/></xs:restriction></xs:simpleType></xs:element>
      <xs:element name="material" type="xs:string"/>
      <xs:element name="toleranceMm"><xs:simpleType><xs:restriction base="xs:decimal">
        <xs:minExclusive value="0"/><xs:maxInclusive value="1"/></xs:restriction></xs:simpleType>
      </xs:element>
      <xs:element name="revision" type="xs:positiveInteger"/>
    </xs:sequence></xs:complexType>
  </xs:element>
</xs:schema>"""

MAX_BYTES = 8 * 1024
_SCHEMA = etree.XMLSchema(etree.fromstring(XSD))
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False,
                          huge_tree=False, remove_comments=True)
_NS = "{urn:desk:part:1}"


def parse(xml: str) -> tuple[Doc | None, list[str]]:
    """A Doc built from the spec, or the list of reasons it was refused."""
    data = xml.encode()
    if len(data) > MAX_BYTES:
        return None, [f"document is larger than {MAX_BYTES} bytes"]
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        return None, ["DTD and entity declarations are not accepted"]
    try:
        root = etree.fromstring(data, _PARSER)
    except etree.XMLSyntaxError as exc:
        return None, [f"not well-formed: {exc}"]
    if not _SCHEMA.validate(root):
        return None, [f"line {e.line}: {e.message}" for e in list(_SCHEMA.error_log)[:5]]
    field = {c.tag.removeprefix(_NS): (c.text or "").strip() for c in root}
    text = (f"Part {field['partNumber']} ({field['name']}) for project {field['project']}, "
            f"revision {field['revision']}. Material: {field['material']}. "
            f"Tolerance: {field['toleranceMm']} mm.")
    return Doc("", field["partNumber"] + " " + field["name"], field["project"], text), []
