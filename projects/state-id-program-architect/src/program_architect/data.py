"""Decision options, requirement catalogue and three fictional agencies. All figures are synthetic."""

from __future__ import annotations

PROCUREMENT_LIMIT = 250_000
BID_WEEKS = 12

# decision -> option -> (label, one-time cost in USD, weeks)
OPTIONS: dict[str, dict[str, tuple[str, int, int]]] = {
    "format": {
        "mdoc": ("mobile licence (ISO 18013-5 mdoc)", 180_000, 8),
        "sd_jwt_vc": ("selective-disclosure web credential (SD-JWT VC)", 150_000, 6),
        "both": ("both formats", 280_000, 12),
    },
    "presentation": {
        "proximity": ("in person, no network (proximity)", 120_000, 6),
        "online": ("online (OpenID4VP)", 160_000, 8),
        "both": ("in person and online", 250_000, 12),
    },
    "revocation": {
        "status_list": ("published status list", 70_000, 3),
        "short_lived": ("short-lived credentials, reissued daily", 110_000, 5),
        "none": ("no revocation", 0, 0),
    },
    "verifier_logging": {
        "none": ("issuer never learns where a credential is shown", 0, 0),
        "aggregate": ("anonymous counts only", 40_000, 2),
        "full": ("every verification logged", 60_000, 2),
    },
    "wallet": {
        "state_app": ("state-built wallet app", 420_000, 16),
        "third_party": ("third-party wallets only", 60_000, 4),
        "both": ("state app and third-party wallets", 470_000, 18),
    },
    "legacy": {
        "batch_export": ("nightly export from the existing system", 90_000, 5),
        "api_adapter": ("adapter service in front of the existing system", 260_000, 12),
        "replace": ("replace the existing system", 1_400_000, 52),
    },
    "proofing": {
        "ial1": ("remote self-asserted proofing (IAL1)", 30_000, 2),
        "ial2": ("evidence-checked proofing (IAL2)", 140_000, 6),
    },
    "hosting": {
        "gov_cloud": ("government cloud region", 220_000, 6),
        "commercial": ("commercial cloud region", 120_000, 3),
    },
    "keys": {
        "hsm": ("hardware security module", 160_000, 6),
        "cloud_kms": ("cloud key service", 60_000, 2),
        "software": ("software keys", 0, 0),
    },
}

# Sequenced delivery: groups run one after another, decisions inside a group run in parallel.
GROUPS: list[tuple[str, list[str]]] = [
    ("Foundation: keys, identity proofing, hosting", ["keys", "proofing", "hosting"]),
    ("Integration: legacy records and credential format", ["legacy", "format"]),
    ("Service: wallet, presentation, revocation, logging policy",
     ["wallet", "presentation", "revocation", "verifier_logging"]),
]

# requirement id -> (short name, predicate over a decisions dict, why a program needs it, option hint)
REQS: dict[str, dict] = {
    "privacy": {
        "name": "No tracking of where a credential is shown",
        "ok": lambda d: d["verifier_logging"] == "none" and d["revocation"] != "short_lived",
        "why": "Logging verifications, or reissuing daily so the issuer sees every holder, lets the "
               "state build a record of where residents present their identity.",
        "levers": {"verifier_logging": "none", "revocation": "status_list"},
    },
    "offline": {
        "name": "Verifiable with no network (rural enforcement)",
        "ok": lambda d: d["presentation"] in ("proximity", "both"),
        "why": "Officers and field inspectors check credentials where there is no signal.",
        "levers": {"presentation": "proximity"},
    },
    "online": {
        "name": "Presentable to the online portal",
        "ok": lambda d: d["presentation"] in ("online", "both"),
        "why": "Residents prove who they are to the agency's web services from home.",
        "levers": {"presentation": "online"},
    },
    "access": {
        "name": "Wallet meets the state accessibility standard",
        "ok": lambda d: d["wallet"] in ("state_app", "both"),
        "why": "The state can only guarantee screen-reader and large-print behaviour in a wallet it "
               "builds and tests itself.",
        "levers": {"wallet": "state_app"},
    },
    "ial2": {
        "name": "Identity proofed to IAL2 before issuance",
        "ok": lambda d: d["proofing"] == "ial2",
        "why": "Benefit payments require evidence-checked identity (NIST SP 800-63A).",
        "levers": {"proofing": "ial2"},
    },
    "govcloud": {
        "name": "Resident data stays in a government cloud region",
        "ok": lambda d: d["hosting"] == "gov_cloud",
        "why": "State data-residency policy covers resident identity data.",
        "levers": {"hosting": "gov_cloud"},
    },
    "hsm": {
        "name": "Signing keys held in hardware",
        "ok": lambda d: d["keys"] == "hsm",
        "why": "The security office requires hardware-protected issuer keys.",
        "levers": {"keys": "hsm"},
    },
    "revoke": {
        "name": "A credential can be revoked within a day",
        "ok": lambda d: d["revocation"] in ("status_list", "short_lived"),
        "why": "A suspended licence or a stolen credential must stop working quickly.",
        "levers": {"revocation": "status_list"},
    },
    "keep_legacy": {
        "name": "Existing records system stays in service",
        "ok": lambda d: d["legacy"] != "replace",
        "why": "The records system is on a separate funding line and cannot be replaced in this program.",
        "levers": {"legacy": "batch_export"},
    },
    "interop_mdl": {
        "name": "Interoperates with other states' mobile licences",
        "ok": lambda d: d["format"] in ("mdoc", "both"),
        "why": "Out-of-state officers and airports read the ISO 18013-5 format.",
        "levers": {"format": "mdoc"},
    },
    "interop_vc": {
        "name": "Readable by web verifiers (professional reciprocity)",
        "ok": lambda d: d["format"] in ("sd_jwt_vc", "both"),
        "why": "Other states' licensing boards and employers verify through web services.",
        "levers": {"format": "sd_jwt_vc"},
    },
}

CUSTOMERS: dict[str, dict] = {
    "motor-vehicles": {
        "id": "motor-vehicles",
        "name": "Motor Vehicles Agency",
        "blurb": "A mobile driving licence for 4.1 million residents; statute forbids tracking where it is shown.",
        "requirements": ["privacy", "offline", "access", "hsm", "interop_mdl", "keep_legacy"],
        "budget": 1_150_000,
        "weeks": 40,
        "baseline": {"format": "mdoc", "presentation": "both", "revocation": "short_lived",
                     "verifier_logging": "full", "wallet": "third_party", "legacy": "replace",
                     "proofing": "ial1", "hosting": "commercial", "keys": "cloud_kms"},
        "facts": ["4.1 million licence holders", "records on a 1990s mainframe",
                  "statute bans a record of where a licence is presented",
                  "rural enforcement officers work offline"],
    },
    "benefits-agency": {
        "id": "benefits-agency",
        "name": "Benefits Agency",
        "blurb": "A benefits eligibility credential for the online portal; payments need strong identity proofing.",
        "requirements": ["ial2", "online", "privacy", "govcloud", "keep_legacy", "interop_vc", "revoke"],
        "budget": 800_000,
        "weeks": 36,
        "baseline": {"format": "mdoc", "presentation": "proximity", "revocation": "none",
                     "verifier_logging": "full", "wallet": "both", "legacy": "api_adapter",
                     "proofing": "ial1", "hosting": "commercial", "keys": "software"},
        "facts": ["1.3 million enrolled households", "eligibility data in a COBOL batch system",
                  "payments require evidence-checked identity",
                  "resident data must stay in a government cloud region"],
    },
    "licensing-board": {
        "id": "licensing-board",
        "name": "Professional Licensing Board",
        "blurb": "Reciprocal professional licences recognised across states; the program fits its budget, just.",
        "requirements": ["interop_vc", "interop_mdl", "revoke", "offline", "govcloud", "hsm"],
        "budget": 1_050_000,
        "weeks": 40,
        "baseline": {"format": "sd_jwt_vc", "presentation": "online", "revocation": "none",
                     "verifier_logging": "aggregate", "wallet": "third_party", "legacy": "batch_export",
                     "proofing": "ial2", "hosting": "commercial", "keys": "cloud_kms"},
        "facts": ["210 thousand licence holders in 38 professions",
                  "reciprocity agreements with neighbouring states",
                  "inspectors verify licences on site, often offline"],
    },
}

BASE_ORDER = ["format", "presentation", "revocation", "verifier_logging", "wallet", "legacy",
              "proofing", "hosting", "keys"]
