"""Control catalog: one row per control, mapped to five frameworks and to the infrastructure that evidences it.

The crosswalk is an illustrative mapping for planning, not a substitute for the standard text.
"""
from __future__ import annotations

FRAMEWORKS = {
    "soc2": "SOC 2",
    "iso27001": "ISO 27001:2022",
    "hipaa": "HIPAA Security Rule",
    "nist_csf": "NIST CSF 2.0",
    "cmmc": "CMMC Level 2",
}

OWNERS = {
    "eng_lead": ("Engineering lead", 2.0),
    "it_admin": ("IT administrator", 2.0),
    "security_pm": ("Security program manager", 3.0),
    "people_ops": ("People operations", 1.0),
    "exec": ("Executive sponsor", 0.5),
}

# id, title, domain, risk(1-5), effort days, owner, depends on, intake question, refs, where it shows up in infrastructure
_ROWS = [
    ("IAM-MFA", "MFA on every workforce and cloud account", "Access", 5, 2, "it_admin", [],
     "Is MFA enforced for all staff, the identity provider and the cloud console?",
     {"soc2": ["CC6.1"], "iso27001": ["A.8.5"], "hipaa": ["164.312(d)"], "nist_csf": ["PR.AA-03"], "cmmc": ["IA.L2-3.5.3"]},
     "IdP policy; AWS IAM account password policy and root MFA"),
    ("IAM-LEAST", "Least-privilege roles, no wildcard policies", "Access", 5, 5, "eng_lead", ["IAM-MFA"],
     "Are cloud permissions granted by role with no admin-wide wildcard policies?",
     {"soc2": ["CC6.3"], "iso27001": ["A.5.15", "A.8.2"], "hipaa": ["164.312(a)(1)"], "nist_csf": ["PR.AA-05"], "cmmc": ["AC.L2-3.1.5"]},
     "Terraform aws_iam_policy / aws_iam_role statements; Kubernetes RBAC"),
    ("IAM-REVIEW", "Quarterly access reviews", "Access", 3, 3, "security_pm", ["IAM-LEAST"],
     "Do owners review who has access to each system at least quarterly, with a record?",
     {"soc2": ["CC6.2", "CC6.3"], "iso27001": ["A.5.18"], "hipaa": ["164.308(a)(4)"], "nist_csf": ["PR.AA-05"], "cmmc": ["AC.L2-3.1.1"]},
     "Review export from IdP and cloud IAM, signed off in the ticketing system"),
    ("IAM-OFFBOARD", "Offboarding within one business day", "Access", 4, 2, "people_ops", [],
     "Is access removed within one business day of a departure, by checklist?",
     {"soc2": ["CC6.2"], "iso27001": ["A.5.18"], "hipaa": ["164.308(a)(3)"], "nist_csf": ["PR.AA-01"], "cmmc": ["AC.L2-3.1.1"]},
     "HR system leaver event to IdP deprovisioning"),
    ("ENC-REST", "Encryption at rest for data stores", "Data", 5, 3, "eng_lead", [],
     "Are databases, buckets and volumes encrypted at rest?",
     {"soc2": ["CC6.1", "C1.1"], "iso27001": ["A.8.24"], "hipaa": ["164.312(a)(2)(iv)"], "nist_csf": ["PR.DS-01"], "cmmc": ["SC.L2-3.13.16"]},
     "aws_s3_bucket, aws_db_instance storage_encrypted, EBS defaults"),
    ("ENC-TRANSIT", "TLS for all data in transit", "Data", 4, 2, "eng_lead", [],
     "Is all customer traffic and internal service traffic encrypted with current TLS?",
     {"soc2": ["CC6.7"], "iso27001": ["A.8.24"], "hipaa": ["164.312(e)(1)"], "nist_csf": ["PR.DS-02"], "cmmc": ["SC.L2-3.13.8"]},
     "Load balancer listeners, ingress TLS, service mesh policy"),
    ("KEY-ROT", "Managed keys with rotation", "Data", 3, 2, "eng_lead", ["ENC-REST"],
     "Are encryption keys held in a key service with automatic rotation?",
     {"soc2": ["CC6.1"], "iso27001": ["A.8.24"], "hipaa": ["164.312(a)(2)(iv)"], "nist_csf": ["PR.DS-01"], "cmmc": ["SC.L2-3.13.10"]},
     "aws_kms_key enable_key_rotation"),
    ("SEC-MGMT", "Secrets in a manager, not in code or manifests", "Data", 4, 3, "eng_lead", [],
     "Are credentials kept in a secrets manager and kept out of repositories and manifests?",
     {"soc2": ["CC6.1"], "iso27001": ["A.8.24", "A.5.17"], "hipaa": ["164.312(a)(1)"], "nist_csf": ["PR.AA-01"], "cmmc": ["IA.L2-3.5.10"]},
     "Kubernetes Secret manifests, Terraform variables, repo scanning"),
    ("DATA-PUBLIC", "No publicly readable storage", "Data", 5, 1, "eng_lead", [],
     "Is public access blocked on all storage buckets unless explicitly approved?",
     {"soc2": ["CC6.1", "C1.1"], "iso27001": ["A.8.3"], "hipaa": ["164.312(a)(1)"], "nist_csf": ["PR.DS-01"], "cmmc": ["AC.L2-3.1.22"]},
     "aws_s3_bucket_public_access_block"),
    ("LOG-AUDIT", "Audit logging on cloud and identity", "Detection", 5, 2, "eng_lead", [],
     "Are cloud and identity audit logs on, centralised and kept for at least a year?",
     {"soc2": ["CC7.2"], "iso27001": ["A.8.15"], "hipaa": ["164.312(b)"], "nist_csf": ["PR.PS-04"], "cmmc": ["AU.L2-3.3.1"]},
     "aws_cloudtrail (multi-region), IdP logs"),
    ("LOG-MON", "Alerting on security events", "Detection", 4, 5, "eng_lead", ["LOG-AUDIT"],
     "Does someone get alerted, with an on-call path, on suspicious events in those logs?",
     {"soc2": ["CC7.2", "CC7.3"], "iso27001": ["A.8.16"], "hipaa": ["164.308(a)(1)(ii)(D)"], "nist_csf": ["DE.CM-01"], "cmmc": ["AU.L2-3.3.5"]},
     "CloudWatch alarms, SIEM rules, paging"),
    ("NET-ADMIN", "No administration ports open to the internet", "Network", 5, 1, "eng_lead", [],
     "Are SSH and RDP closed to the internet, with access through a bastion or session manager?",
     {"soc2": ["CC6.6"], "iso27001": ["A.8.20"], "hipaa": ["164.312(a)(1)"], "nist_csf": ["PR.IR-01"], "cmmc": ["SC.L2-3.13.1"]},
     "aws_security_group ingress on 22 and 3389"),
    ("NET-PUBDB", "Databases not reachable from the internet", "Network", 5, 1, "eng_lead", [],
     "Are all databases in private subnets with no public endpoint?",
     {"soc2": ["CC6.6"], "iso27001": ["A.8.22"], "hipaa": ["164.312(a)(1)"], "nist_csf": ["PR.IR-01"], "cmmc": ["SC.L2-3.13.1"]},
     "aws_db_instance publicly_accessible"),
    ("NET-SEG", "Network policy between workloads", "Network", 3, 3, "eng_lead", [],
     "Do production workloads run under default-deny network policies?",
     {"soc2": ["CC6.6"], "iso27001": ["A.8.22"], "nist_csf": ["PR.IR-01"], "cmmc": ["SC.L2-3.13.5"]},
     "Kubernetes NetworkPolicy"),
    ("K8S-PRIV", "Hardened container baseline", "Platform", 4, 3, "eng_lead", [],
     "Do containers run non-privileged and without host namespaces?",
     {"soc2": ["CC6.8"], "iso27001": ["A.8.9"], "nist_csf": ["PR.PS-01"], "cmmc": ["CM.L2-3.4.2"]},
     "Pod securityContext, hostNetwork, privileged"),
    ("CHG-MGMT", "Reviewed, traceable changes and pinned images", "Platform", 4, 3, "eng_lead", [],
     "Does every production change get a reviewed pull request, with images pinned by version?",
     {"soc2": ["CC8.1"], "iso27001": ["A.8.32"], "hipaa": ["164.308(a)(8)"], "nist_csf": ["PR.PS-01"], "cmmc": ["CM.L2-3.4.3"]},
     "Branch protection, CI, container image tags"),
    ("VULN-SCAN", "Vulnerability scanning with fix deadlines", "Platform", 4, 3, "eng_lead", [],
     "Are images and hosts scanned continuously, with fix deadlines by severity?",
     {"soc2": ["CC7.1"], "iso27001": ["A.8.8"], "hipaa": ["164.308(a)(1)(ii)(A)"], "nist_csf": ["ID.RA-01"], "cmmc": ["RA.L2-3.11.2"]},
     "Registry scanning, cloud inspector, dependency alerts"),
    ("BCP-BACKUP", "Backups with retention", "Resilience", 4, 2, "eng_lead", [],
     "Are production databases backed up automatically, with retention of at least 7 days?",
     {"soc2": ["A1.2"], "iso27001": ["A.8.13"], "hipaa": ["164.308(a)(7)"], "nist_csf": ["PR.DS-11"], "cmmc": ["MP.L2-3.8.9"]},
     "aws_db_instance backup_retention_period, snapshot policy"),
    ("BCP-DR", "Tested recovery plan", "Resilience", 3, 4, "security_pm", ["BCP-BACKUP"],
     "Was a restore from backup tested in the last year, with a written recovery plan?",
     {"soc2": ["A1.3", "CC9.1"], "iso27001": ["A.5.30"], "hipaa": ["164.308(a)(7)"], "nist_csf": ["RC.RP-01"]},
     "Restore test record, DR runbook"),
    ("IR-PLAN", "Incident response plan and tabletop", "Governance", 4, 3, "security_pm", [],
     "Is there a written incident response plan that was exercised in the last year?",
     {"soc2": ["CC7.4", "CC7.3"], "iso27001": ["A.5.24"], "hipaa": ["164.308(a)(6)"], "nist_csf": ["RS.MA-01"], "cmmc": ["IR.L2-3.6.1"]},
     "Plan document, tabletop notes, breach notification template"),
    ("RISK-ASSESS", "Annual risk assessment", "Governance", 4, 4, "security_pm", [],
     "Was a documented risk assessment done in the last 12 months, with a treatment plan?",
     {"soc2": ["CC3.2"], "iso27001": ["6.1.2"], "hipaa": ["164.308(a)(1)(ii)(A)"], "nist_csf": ["ID.RA-05"], "cmmc": ["RA.L2-3.11.1"]},
     "Risk register"),
    ("POL-CORE", "Approved core security policies", "Governance", 3, 4, "exec", [],
     "Are the core security policies written, approved by leadership and acknowledged by staff?",
     {"soc2": ["CC1.1", "CC2.1"], "iso27001": ["5.2", "A.5.1"], "hipaa": ["164.316(b)(1)"], "nist_csf": ["GV.PO-01"], "cmmc": ["AT.L2-3.2.1"]},
     "Policy set in a document store with approvals"),
    ("VEN-RISK", "Vendor risk reviews", "Governance", 3, 3, "security_pm", [],
     "Are vendors that touch customer data reviewed, with agreements on file?",
     {"soc2": ["CC9.2"], "iso27001": ["A.5.19"], "hipaa": ["164.308(b)(1)"], "nist_csf": ["GV.SC-01"], "cmmc": ["SR.L2-3.17.2"]},
     "Vendor register, signed data processing or business associate agreements"),
    ("HR-TRAIN", "Security awareness training", "People", 3, 2, "people_ops", [],
     "Does every employee complete security training at hire and every year?",
     {"soc2": ["CC1.4", "CC2.2"], "iso27001": ["A.6.3"], "hipaa": ["164.308(a)(5)"], "nist_csf": ["PR.AT-01"], "cmmc": ["AT.L2-3.2.1"]},
     "Training platform completion report"),
    ("HR-BG", "Background checks at hire", "People", 2, 1, "people_ops", [],
     "Are background checks done before access is granted, as the law allows?",
     {"soc2": ["CC1.4"], "iso27001": ["A.6.1"], "hipaa": ["164.308(a)(3)"], "nist_csf": ["GV.RR-04"]},
     "Hiring checklist"),
    ("ASSET-INV", "Asset and data inventory", "Governance", 3, 3, "it_admin", [],
     "Is there a current inventory of systems, devices and where customer data lives?",
     {"soc2": ["CC6.1"], "iso27001": ["A.5.9"], "hipaa": ["164.310(d)(1)"], "nist_csf": ["ID.AM-01"], "cmmc": ["CM.L2-3.4.1"]},
     "Cloud asset export, MDM device list, data map"),
    ("END-MDM", "Managed, encrypted laptops", "Endpoint", 4, 3, "it_admin", ["ASSET-INV"],
     "Are all laptops enrolled in device management with disk encryption and screen lock?",
     {"soc2": ["CC6.7", "CC6.8"], "iso27001": ["A.8.1"], "hipaa": ["164.310(d)(1)"], "nist_csf": ["PR.PS-01"], "cmmc": ["MP.L2-3.8.1"]},
     "MDM compliance report"),
]

CONTROLS = {
    r[0]: {"id": r[0], "title": r[1], "domain": r[2], "risk": r[3], "effort": r[4], "owner": r[5],
           "deps": r[6], "question": r[7], "refs": r[8], "infra": r[9]}
    for r in _ROWS
}
ORDER = [r[0] for r in _ROWS]


def controls_for(frameworks: list[str]) -> list[str]:
    return [c for c in ORDER if any(CONTROLS[c]["refs"].get(f) for f in frameworks)]


def validate_frameworks(frameworks: list[str]) -> list[str]:
    bad = [f for f in frameworks if f not in FRAMEWORKS]
    if bad or not frameworks:
        raise ValueError(
            f"Framework not in the catalog: {', '.join(bad) or '(none chosen)'}. "
            f"Covered: {', '.join(FRAMEWORKS)}. Nothing is invented for a framework without a mapping.")
    return frameworks
