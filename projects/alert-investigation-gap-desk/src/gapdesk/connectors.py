"""One class per security product. Each answers questions from its own records and returns cited evidence.

`weight` is positive when the finding points to an attack and negative when it explains the activity away."""


class Connector:
    key = ""
    name = ""
    kind = ""
    calls = 1
    seconds = 2.0

    def ask(self, question: str, alert: dict) -> tuple[int, str]:
        return getattr(self, question)(alert["facts"], alert)


class Siem(Connector):
    key, name, kind, seconds = "siem", "SIEM log search", "SIEM", 6.0

    def signin_history(self, f, a):
        if f.get("fails", 0) >= 10:
            return 3, f"{f['fails']} failed sign-ins for {a['subject']} in the hour before success"
        return 0, f"{f.get('fails', 0)} failed sign-ins for {a['subject']} in the hour before"

    def vpn_egress(self, f, a):
        return (-4, f"{a['entity']} is a company VPN exit node") if f.get("vpn") else (0, f"{a['entity']} is not a company address")


class Edr(Connector):
    key, name, kind, seconds = "edr", "Endpoint detection", "EDR", 9.0

    def process_tree(self, f, a):
        parent = f["parent"]
        if parent in ("winword.exe", "excel.exe"):
            return 4, f"PowerShell was started by {parent}, a document application"
        if parent in ("buildagent.exe", "ccmexec.exe", "msiexec.exe"):
            return -2, f"PowerShell was started by {parent}, a management tool"
        return 0, f"Parent process is {parent}"

    def memory_access(self, f, a):
        return (6, f"Process opened lsass.exe memory on {a['entity']}") if f.get("lsass") else (0, "No credential memory access")

    def outbound(self, f, a):
        return (1, "Outbound connection to an external host") if f.get("outbound") else (0, "No outbound connection")


class Idp(Connector):
    key, name, kind = "idp", "Identity provider", "IdP"

    def mfa_events(self, f, a):
        mfa = f.get("mfa")
        if mfa == "fatigue":
            return 4, "Repeated MFA push prompts, then one approval"
        if mfa == "token_reuse":
            return 5, "Session token used from two countries, no new MFA challenge"
        return -1, "MFA passed normally on the registered device"


class CloudAudit(Connector):
    key, name, kind, seconds = "cloud", "Cloud audit trail", "Cloud", 7.0

    def key_calls(self, f, a):
        api = f["api"]
        if any(x in api for x in ("CreateUser", "AttachUserPolicy", "StopLogging")):
            return 6, f"Key called {api}: it changes who has access or what is logged"
        if "ListBuckets" in api:
            return 2, f"Key listed and read storage: {api}"
        return 0, f"Key only called {api}"

    def new_network(self, f, a):
        return (2, f"First time this key is seen from the network of {a['entity']}") if f.get("new_asn") else (0, "Known network")

    def app_record(self, f, a):
        if f["verified"]:
            return -3, "Publisher of the app is verified"
        return 3, "Publisher of the app is not verified"

    def scopes(self, f, a):
        s = f["scopes"]
        return (2, f"Granted mailbox scopes: {s}") if "Mail." in s else (-1, f"Granted scopes: {s}")


class ThreatIntel(Connector):
    key, name, kind, seconds = "intel", "Threat intelligence", "Intel", 1.0

    def reputation(self, f, a):
        return (3, "Source address is on a current blocklist") if f.get("ip_bad") else (0, "No reports for the source")


class Ticketing(Connector):
    key, name, kind, seconds = "tickets", "Change and travel tickets", "SOAR / ITSM", 3.0

    def approved_change(self, f, a):
        return (-3, f"Ticket covers this activity: {f['ticket']}") if f.get("ticket") else (0, "No ticket covers this")


class MailAudit(Connector):
    key, name, kind, seconds = "mail", "Mailbox audit", "SaaS", 5.0

    def inbox_rules(self, f, a):
        return (4, "Forwarding and delete rules created minutes after the grant") if f.get("rules") else (0, "No new mailbox rules")


CONNECTORS = {c.key: c for c in (Siem(), Edr(), Idp(), CloudAudit(), ThreatIntel(), Ticketing(), MailAudit())}
