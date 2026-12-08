"""SOC 2 style control statements (own wording) and the question a bank partner asks about each."""

CONTROLS = {
    "CC6.1": ("Logical access: strong authentication, secrets kept out of code",
              "How do you protect administrator and production access?"),
    "CC6.2": ("Access is removed promptly when people leave",
              "How quickly is access revoked after offboarding, and how do you prove it?"),
    "CC6.3": ("Least privilege for people, services and AI agents",
              "How do you scope service permissions and what can your AI tooling do on its own?"),
    "CC6.6": ("Network boundary: only intended services are reachable from the internet",
              "Which systems are internet-facing and how is that reviewed?"),
    "CC6.7": ("Data and devices are encrypted, keys are managed",
              "Are laptops and data stores encrypted, and how are keys rotated?"),
    "C1.1": ("Confidential data (KYC documents, statements) is not exposed",
             "Where is customer identity data stored and who can read it?"),
    "CC7.2": ("Security events are logged centrally and alerts fire on abuse",
              "Which alerts cover account takeover, privileged access and unusual money movement?"),
    "CC8.1": ("Changes to production are reviewed and authorised",
              "Who reviews code that touches money movement before it ships?"),
    "A1.3": ("Backups are restored on a schedule, not just taken",
             "When was the ledger database last restored from backup in a test?"),
    "CC3.2": ("Risk assessment is performed and kept current", ""),
    "CC9.2": ("Vendors and sponsor-bank obligations are reviewed", ""),
}
NOT_ASSESSED = {"CC3.2": "needs a risk register as an evidence source",
                "CC9.2": "needs vendor inventory and questionnaires as an evidence source"}
