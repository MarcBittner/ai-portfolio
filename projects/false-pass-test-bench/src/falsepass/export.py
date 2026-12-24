import csv
import io
import xml.etree.ElementTree as ET

from .judge import LABELS


def _cell(value) -> str:
    text = str(value)
    return "'" + text if text[:1] in "=+-@\t\r" else text  # keeps a spreadsheet from running it as a formula


def matrix_csv(ws: dict, result: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Requirement", "Requirement text", "Test", "Result on build", "Caught by this test",
                "Caught by all its tests", "Verdict", "Reason", "Build", "Evidence id"])
    texts = {r["id"]: r["text"] for r in ws["requirements"]}
    for r in result["requirements"]:
        for t in [t for t in result["tests"] if t["requirement"] == r["id"]] or [None]:
            on_build = t["build"]["result"] if t and t["build"] else "not run"
            alone = f"{sum(b['caught'] for b in t['broken'])} of {len(t['broken'])}" if t and t["broken"] else ""
            w.writerow(map(_cell, [r["id"], texts[r["id"]], t["id"] if t else "", on_build, alone,
                                   f"{r['caught']} of {r['tried']}", LABELS[r["verdict"]], r["reason"],
                                   result["build"], t["evidence"] if t else ""]))
    return out.getvalue()


def _xml_safe(text: str) -> str:
    return "".join(c for c in text if c in "\t\n" or " " <= c <= "\ud7ff" or "\ue000" <= c <= "\ufffd")


def junit_xml(result: dict) -> str:
    rows = result["requirements"]
    suite = ET.Element("testsuite", name=f"requirements on build {result['build']}", tests=str(len(rows)),
                       failures=str(sum(r["verdict"] != "good" for r in rows)))
    for r in rows:
        case = ET.SubElement(suite, "testcase", classname="requirements", name=r["id"])
        if r["verdict"] != "good":
            ET.SubElement(case, "failure", type=r["verdict"],
                          message=_xml_safe(f"{LABELS[r['verdict']]}: {r['reason']}"))
    ET.indent(suite)
    return ET.tostring(suite, encoding="unicode", xml_declaration=True) + "\n"
