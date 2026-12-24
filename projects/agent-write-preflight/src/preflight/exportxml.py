"""Reads an update set export. Nothing in it is trusted: no entities, no external files, a size limit."""
from dataclasses import dataclass, field
from xml.etree.ElementTree import Element, ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring

MAX_BYTES = 5_000_000
MAX_RECORDS = 20_000


class ExportError(ValueError):
    pass


@dataclass
class Record:
    table: str
    sys_id: str
    values: dict = field(default_factory=dict)
    display: dict = field(default_factory=dict)

    def get(self, name: str, default: str = "") -> str:
        return self.values.get(name, default)

    def on(self, name: str, default: str = "false") -> bool:
        return (self.values.get(name) or default) == "true"


def _parse(data: bytes | str, what: str) -> Element:
    try:
        return fromstring(data, forbid_dtd=True)
    except DefusedXmlException as e:
        raise ExportError(f"{what} declares a document type or entities, which an update set never does") from e
    except (ParseError, ValueError, LookupError) as e:
        raise ExportError(f"{what} is not well-formed XML ({e})") from e


def read_export(data: bytes) -> tuple[list[Record], list[str]]:
    """The records of the export and what could not be read in it."""
    if len(data) > MAX_BYTES:
        raise ExportError(f"The export is larger than {MAX_BYTES // 1_000_000} MB")
    if data[:2] == b"PK":
        raise ExportError("This is a zip file. Unpack it and send the XML inside")
    root = _parse(data, "The file")
    if root.tag != "unload":
        raise ExportError(f"Expected an update set export that starts with <unload>, found <{root.tag[:60]}>")
    records, problems = [], []
    for entry in root:
        if entry.tag == "sys_remote_update_set":
            continue
        if entry.tag != "sys_update_xml":
            records.append(_record(entry))  # a plain "export to XML" holds the records directly
            continue
        if entry.findtext("action") == "DELETE":
            continue
        name = (entry.findtext("target_name") or entry.findtext("name") or "record")[:120]
        try:
            payload = _parse((entry.findtext("payload") or "").strip(), f"The payload of '{name}'")
        except ExportError as e:
            problems.append(str(e))
            continue
        records += [_record(node) for node in payload if node.get("action") != "DELETE"]
        if len(records) > MAX_RECORDS:
            raise ExportError(f"The export holds more than {MAX_RECORDS} records")
    if not records:
        raise ExportError("No rule record could be read in this export" + (f": {problems[0]}" if problems else ""))
    return records, problems


def _record(node: Element) -> Record:
    r = Record(node.tag, node.findtext("sys_id") or "")
    for child in node:
        r.values[child.tag] = child.text or ""
        shown = child.get("display_value") or child.get("name")
        if shown:
            r.display[child.tag] = shown
    return r
