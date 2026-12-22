"""Invented alerts. `truth` is the analyst's answer and is only read by the replay, never by the engine."""

CLASSES = {
    "signin": "Impossible travel sign-in",
    "powershell": "Encoded PowerShell on a host",
    "accesskey": "Access key used from a new network",
    "consent": "OAuth app granted mailbox access",
}

PEOPLE = ["a.okafor", "b.lindqvist", "c.moreau", "d.tanaka", "e.novak", "f.ibrahim", "g.castillo", "h.weiss"]


def _alert(n, cls, subject, entity, truth, note, **facts):
    return {"id": f"ALR-{n:02d}", "class": cls, "title": CLASSES[cls], "subject": subject, "entity": entity, "truth": truth, "note": note, "facts": facts}


def _build():
    out = []

    def add(cls, entity, truth, note, **facts):
        n = len(out) + 1
        out.append(_alert(n, cls, PEOPLE[(n - 1) % len(PEOPLE)], entity, truth, note, **facts))

    # sign-ins
    add("signin", "203.0.113.40", "malicious", "Password spray, then a push approved on the ninth prompt.", new_country=True, fails=34, mfa="fatigue", ip_bad=True)
    add("signin", "198.51.100.7", "benign", "Company VPN exit node in another country.", new_country=True, fails=0, mfa="passed", vpn=True)
    add("signin", "203.0.113.88", "malicious", "Stolen session token replayed. No password was typed.", new_country=True, fails=0, mfa="token_reuse")
    add("signin", "192.0.2.15", "benign", "Travelling, with an approved travel ticket.", new_country=True, fails=1, mfa="passed", ticket="Travel to Lisbon, approved")
    add("signin", "203.0.113.41", "malicious", "Same source as the spray. MFA prompt bombing.", new_country=True, fails=21, mfa="fatigue", ip_bad=True)
    add("signin", "192.0.2.99", "benign", "Mistyped password three times at an airport.", new_country=True, fails=3, mfa="passed", ticket="Conference travel")
    # endpoint
    add("powershell", "LT-4471", "malicious", "Office document started PowerShell that pulled a loader.", parent="winword.exe", ip_bad=True, outbound=True)
    add("powershell", "SRV-BUILD-2", "benign", "Build server runs an encoded deploy script every night.", parent="buildagent.exe", outbound=False, ticket="Nightly deploy job")
    add("powershell", "LT-2210", "malicious", "Spreadsheet macro reading credential memory.", parent="excel.exe", outbound=False, lsass=True)
    add("powershell", "SRV-FILE-1", "benign", "Management agent inventory script.", parent="ccmexec.exe", outbound=False)
    add("powershell", "SRV-BUILD-3", "malicious", "Attacker used the build agent during a real change window.", parent="buildagent.exe", outbound=True, lsass=True, ticket="Patch window, build farm")
    add("powershell", "LT-9031", "benign", "Signed installer from the software portal.", parent="msiexec.exe", outbound=True)
    # cloud keys
    add("accesskey", "key AKIA...7Q2D", "malicious", "Key leaked in a public repository, then used to list buckets.", api="ListBuckets,GetObject", new_asn=True, ip_bad=True)
    add("accesskey", "key AKIA...M41C", "benign", "New CI provider, announced in a change ticket.", api="PutObject", new_asn=True, ticket="Move CI to new provider")
    add("accesskey", "key AKIA...9KXF", "malicious", "Key used to create a second admin user.", api="CreateUser,AttachUserPolicy", new_asn=True)
    add("accesskey", "key AKIA...B08R", "benign", "Developer running reads from home broadband.", api="DescribeInstances", new_asn=True, ticket="Remote work")
    add("accesskey", "key AKIA...TT5E", "malicious", "Trail logging switched off before anything else.", api="StopLogging", new_asn=True)
    add("accesskey", "key AKIA...H2LW", "benign", "Backup vendor moved data centres.", api="PutObject", new_asn=True, ticket="Backup vendor migration")
    # consent grants: no playbook ships for this class
    add("consent", "app 'Doc Converter Pro'", "malicious", "Unverified app asking only for files, then mailbox rules appeared.", scopes="Files.Read,offline_access", verified=False, rules=True)
    add("consent", "app 'Calendar Sync'", "benign", "Verified publisher, calendar scope only.", scopes="Calendars.Read", verified=True)
    add("consent", "app 'PDF Signer'", "malicious", "Consent link arrived by phishing mail; mailbox then exported.", scopes="Mail.Read,offline_access", verified=False, ip_bad=True)
    add("consent", "app 'CRM Connector'", "benign", "Sales tool approved by IT.", scopes="Mail.Read", verified=True, ticket="CRM rollout")
    add("signin", "203.0.113.57", "malicious", "Phone number taken over, so MFA passed. Only the source address looks wrong.", new_country=True, fails=0, mfa="passed", ip_bad=True)
    return out


ALERTS = _build()
BY_ID = {a["id"]: a for a in ALERTS}
