"""Reads a Trivy JSON report (`trivy image --format json`)."""

SEVERITIES = ("critical", "high", "medium", "low")


def parse_trivy(report: object) -> list[dict]:
    if not isinstance(report, dict) or not isinstance(report.get("Results"), list):
        raise ValueError('Not a Trivy JSON report: expected a top-level "Results" list.')
    found = {}
    for result in report["Results"]:
        if not isinstance(result, dict):
            raise ValueError("Each entry in Results must be an object.")
        target = str(result.get("Target") or report.get("ArtifactName") or "unknown target")
        for v in result.get("Vulnerabilities") or []:
            if not isinstance(v, dict) or not v.get("VulnerabilityID") or not v.get("PkgName"):
                raise ValueError("Each vulnerability needs VulnerabilityID and PkgName.")
            severity = str(v.get("Severity", "")).lower()
            item = {
                "vuln_id": str(v["VulnerabilityID"]),
                "package": str(v["PkgName"]),
                "installed": str(v.get("InstalledVersion", "")),
                "fixed": str(v.get("FixedVersion", "")),
                "severity": severity if severity in SEVERITIES else "low",
                "title": str(v.get("Title") or v["VulnerabilityID"])[:200],
                "target": target,
            }
            found[(item["vuln_id"], item["package"], target)] = item
    return list(found.values())


def to_trivy(target: str, vulns: list[dict]) -> dict:
    return {"SchemaVersion": 2, "ArtifactName": target, "Results": [{"Target": target, "Vulnerabilities": [
        {"VulnerabilityID": v["vuln_id"], "PkgName": v["package"], "InstalledVersion": v["installed"],
         "FixedVersion": v["fixed"], "Severity": v["severity"].upper(), "Title": v["title"]} for v in vulns]}]}
