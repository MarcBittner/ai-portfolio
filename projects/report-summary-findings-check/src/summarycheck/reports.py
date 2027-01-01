"""The made-up reports, their recorded readings and the count over the 80 labelled ones."""

import json
import re
from dataclasses import dataclass

from .check import check
from .read import DATA, rules_read


@dataclass(frozen=True)
class Report:
    id: str
    title: str
    label: str
    findings: tuple[str, ...]
    summary: tuple[str, ...]
    readings: dict


def load(name):
    recorded = json.loads((DATA / "readings.json").read_text())
    reports = []
    for block in re.split(r"^== ", (DATA / name).read_text(), flags=re.MULTILINE)[1:]:
        head, *lines = block.strip().splitlines()
        rid, title, label = head.split(" | ")
        findings = tuple(line[3:] for line in lines if line.startswith("F: "))
        summary = tuple(line[3:] for line in lines if line.startswith("S: "))
        reports.append(Report(rid, title, label, findings, summary, recorded[rid]))
    return reports


DEMO = load("demo.txt")
EVAL = load("eval.txt")
# A fault is caught only by a remark of its own kind on its own sentence.
FAMILIES = {"side": {"side"}, "size": {"size"}, "unsupported": {"unsupported", "certainty"},
            "missing_urgent": {"missing"}}


def trial(reader, reports=None):
    reports = EVAL if reports is None else reports
    missed, false_alarms = [], []
    for report in reports:
        def items(sentence, report=report):
            return report.readings[sentence] if reader == "recorded" else rules_read(sentence)

        remarks = check([(s, items(s)) for s in report.findings], [(s, items(s)) for s in report.summary])["remarks"]
        if report.label == "-":
            if remarks:
                false_alarms.append(report.id)
            continue
        kind, number = report.label.split("@")
        index = int(number) - 1
        if not any(r["type"] in FAMILIES[kind] and (
                index in r["findings"] if kind == "missing_urgent" else r["summary"] == index) for r in remarks):
            missed.append(report.id)
    faulty = sum(r.label != "-" for r in reports)
    return {"faulty": faulty, "clean": len(reports) - faulty, "missed": missed, "false_alarms": false_alarms}
