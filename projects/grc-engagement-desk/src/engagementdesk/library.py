"""Control library: one control, mapped once to four frameworks."""

FRAMEWORKS = ["SOC 2", "ISO 27001", "HIPAA", "PCI DSS"]

# id, name, plain business risk, days evidence stays fresh, days of work to fix, clauses in FRAMEWORKS order
_ROWS = [
    ("mfa", "Multi-factor sign-in", "a stolen password alone could open your production systems", 30, 3,
     ["CC6.1", "A.8.5", "164.312(d)", "8.4.2"]),
    ("access-review", "Quarterly access review", "people may hold access they no longer need", 90, 4,
     ["CC6.3", "A.5.18", "164.308(a)(4)", "7.2.4"]),
    ("offboarding", "Leaver access removed", "former staff may still be able to sign in", 30, 3,
     ["CC6.2", "A.5.18", "164.308(a)(3)(ii)(C)", "8.2.5"]),
    ("encrypt-rest", "Encryption of stored data", "a copied disk or bucket would expose customer data", 30, 5,
     ["CC6.1", "A.8.24", "164.312(a)(2)(iv)", "3.5.1"]),
    ("encrypt-transit", "Encryption in transit", "customer data could be read on the network", 30, 2,
     ["CC6.7", "A.8.24", "164.312(e)(1)", "4.2.1"]),
    ("logging", "Central audit logging", "you could not show who did what after an incident", 30, 6,
     ["CC7.2", "A.8.15", "164.312(b)", "10.2.1"]),
    ("vuln", "Vulnerability scanning and patching", "known software flaws may stay open to attackers", 30, 6,
     ["CC7.1", "A.8.8", "164.308(a)(5)(ii)(B)", "11.3.1"]),
    ("change", "Reviewed changes to production", "one person could ship an unchecked change", 90, 4,
     ["CC8.1", "A.8.32", None, "6.5.1"]),
    ("restore", "Backup restore test", "backups may not restore when you need them", 90, 3,
     ["A1.3", "A.8.13", "164.308(a)(7)(ii)(D)", None]),
    ("ir-test", "Incident response exercise", "the first real incident would also be the first rehearsal", 365, 3,
     ["CC7.5", "A.5.24", "164.308(a)(6)", "12.10.2"]),
    ("vendor", "Vendor security review", "a supplier's weakness could become your breach", 365, 5,
     ["CC9.2", "A.5.19", "164.308(b)(1)", "12.8.4"]),
    ("risk", "Annual risk assessment", "leadership has not signed off on which risks it accepts", 365, 8,
     ["CC3.2", "6.1.2", "164.308(a)(1)(ii)(A)", "12.3.1"]),
    ("training", "Security awareness training", "staff may not spot a phishing message", 365, 2,
     ["CC1.4", "A.6.3", "164.308(a)(5)(i)", "12.6.1"]),
    ("policy", "Approved security policies", "there is no agreed rule for an auditor to test against", 365, 4,
     ["CC5.3", "A.5.1", "164.316(a)", "12.1.1"]),
]

CONTROLS = {
    r[0]: {"id": r[0], "name": r[1], "risk": r[2], "fresh_days": r[3], "fix_days": r[4],
           "clauses": {f: c for f, c in zip(FRAMEWORKS, r[5]) if c}}
    for r in _ROWS
}
