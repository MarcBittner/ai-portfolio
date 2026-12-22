"""Synthetic Design and Development File records for three releases of an invented IVD product."""


def req(i, text, cls, arch, tests):
    return {"id": i, "text": text, "class": cls, "arch": arch, "tests": tests}


def test(i, result, build):
    return {"id": i, "result": result, "build": build}


def review(unit, author, reviewer, cls):
    return {"unit": unit, "author": author, "reviewer": reviewer, "class": cls}


def risk(i, hazard, control, use_related=False, usability_eval=""):
    return {"id": i, "hazard": hazard, "control": control, "use_related": use_related, "usability_eval": usability_eval}


def soup(name, version, anomaly_review):
    return {"name": name, "version": version, "anomaly_review": anomaly_review}


def tool(name, use, validation):
    return {"name": name, "use": use, "validation": validation}


def vuln(i, component, severity, assessment):
    return {"id": i, "component": component, "severity": severity, "assessment": assessment}


def nc(i, summary, status, capa, effectiveness):
    return {"id": i, "summary": summary, "status": status, "capa": capa, "effectiveness": effectiveness}


RELEASES = {
    "variant-pipeline-3.2": {
        "title": "Variant calling pipeline 3.2",
        "team": "Bioinformatics",
        "build": "3.2.0-rc4",
        "change": "New copy-number caller and an updated reference annotation set.",
        "requirements": [
            req("SRS-101", "Reject a sample whose mean coverage is below the validated minimum.", "C",
                ["ARC-QC"], ["VT-11"]),
            req("SRS-102", "Report copy-number losses of one or more exons in the validated gene panel.", "C",
                ["ARC-CNV"], ["VT-12"]),
            req("SRS-103", "Record the annotation database version on every result.", "B", ["ARC-ANNOT"], []),
            req("SRS-104", "Stop the run when the sample identity check fails.", "C", [], ["VT-14"]),
            req("SRS-105", "Write an audit log entry for each pipeline step.", "A", ["ARC-LOG"], ["VT-15"]),
        ],
        "architecture": ["ARC-QC", "ARC-CNV", "ARC-ANNOT", "ARC-LOG"],
        "tests": [test("VT-11", "pass", "3.2.0-rc4"), test("VT-12", "pass", "3.2.0-rc2"),
                  test("VT-14", "pass", "3.2.0-rc4"), test("VT-15", "pass", "3.2.0-rc4")],
        "reviews": [review("coverage_gate", "dev-a", "dev-b", "C"), review("cnv_caller", "dev-c", "dev-c", "C"),
                    review("annotator", "dev-b", "dev-a", "B")],
        "risks": [
            risk("RSK-01", "False negative result from a low-coverage sample", "SRS-101"),
            risk("RSK-02", "Missed exon deletion", "SRS-102"),
            risk("RSK-03", "Result assigned to the wrong patient", "SRS-104"),
            risk("RSK-04", "Stale annotation changes a variant classification", ""),
        ],
        "soup": [soup("aligner", "0.7.17", "reviewed 2026-10"), soup("cnv-kernel", "1.4.0", ""),
                 soup("annotation-client", "", "reviewed 2026-09")],
        "tools": [tool("workflow runner", "executes the validated pipeline", "VAL-007"),
                  tool("benchmark comparer", "judges verification results against a truth set", "")],
        "vulns": [vuln("VULN-31", "annotation-client", "high", "")],
        "ncs": [nc("NC-58", "Sample swap caught at sign-out on version 3.1", "closed", "CAPA-12", "")],
    },
    "report-portal-2.1": {
        "title": "Clinician report portal 2.1",
        "team": "Digital products",
        "build": "2.1.0-rc1",
        "change": "Redesigned result summary page.",
        "requirements": [
            req("SRS-201", "Show the result classification above the fold on the summary page.", "B",
                ["ARC-UI"], ["VT-21"]),
            req("SRS-202", "Release a report only to the ordering clinician's organisation.", "B",
                ["ARC-AUTH"], ["VT-22"]),
        ],
        "architecture": ["ARC-UI", "ARC-AUTH"],
        "tests": [test("VT-21", "pass", "2.1.0-rc1"), test("VT-22", "pass", "2.1.0-rc1")],
        "reviews": [review("summary_page", "dev-d", "dev-e", "B"), review("release_policy", "dev-e", "dev-d", "B")],
        "risks": [
            risk("RSK-11", "Clinician misreads an uncertain result as positive", "SRS-201", use_related=True),
            risk("RSK-12", "Report disclosed to the wrong organisation", "SRS-202"),
        ],
        "soup": [soup("web framework", "15.1", "reviewed 2026-11")],
        "tools": [tool("test runner", "runs verification tests", "VAL-002")],
        "vulns": [vuln("VULN-40", "web framework", "low", "not reachable: feature unused")],
        "ncs": [],
    },
    "classifier-patch-1.4.1": {
        "title": "Variant classifier patch 1.4.1",
        "team": "Bioinformatics",
        "build": "1.4.1",
        "change": "Fix for a rule-ordering defect in variant classification.",
        "requirements": [
            req("SRS-301", "Apply classification rules in the order defined by the approved rule set.", "C",
                ["ARC-RULES"], ["VT-31"]),
        ],
        "architecture": ["ARC-RULES"],
        "tests": [test("VT-31", "pass", "1.4.1")],
        "reviews": [review("rule_engine", "dev-a", "dev-c", "C")],
        "risks": [risk("RSK-21", "Variant reported in the wrong class", "SRS-301")],
        "soup": [soup("rules library", "2.0.3", "reviewed 2026-12")],
        "tools": [tool("test runner", "runs verification tests", "VAL-002")],
        "vulns": [],
        "ncs": [nc("NC-61", "Rule order defect found in post-market complaint", "closed", "CAPA-15",
                   "30-day recheck passed")],
    },
}
