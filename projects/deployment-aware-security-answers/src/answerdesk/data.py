"""Invented vendor facts, answer library and customers."""
from datetime import date

START = date(2027, 3, 1)

MODELS = {
    "saas": {"name": "Single-tenant SaaS", "weeks": 2},
    "cloud": {"name": "Customer cloud", "weeks": 4},
    "onprem": {"name": "On-premises", "weeks": 9},
    "airgap": {"name": "Air-gapped", "weeks": 14},
}

# What is true per deployment model. An answer is only as true as the facts it claims.
FACTS = {
    "key_holder": {"saas": "vendor", "cloud": "customer", "onprem": "customer", "airgap": "customer"},
    "data_location": {"saas": "vendor_account", "cloud": "customer_account", "onprem": "customer_site",
                      "airgap": "customer_site"},
    "vendor_access": {"saas": "vendor_approves", "cloud": "customer_approves", "onprem": "customer_approves",
                      "airgap": "none"},
    "patching": {"saas": "vendor", "cloud": "vendor_in_window", "onprem": "customer", "airgap": "customer_media"},
    "prompts": {"saas": "vendor_models", "cloud": "customer_cloud_models", "onprem": "customer_gpus",
                "airgap": "customer_gpus"},
    "outbound": {"saas": "users_only", "cloud": "metrics", "onprem": "off", "airgap": "off"},
    "soc2_scope": {"saas": "whole_service", "cloud": "software_and_support", "onprem": "software_only",
                   "airgap": "software_only"},
    "recovery": {"saas": "vendor_4h", "cloud": "customer_snapshots", "onprem": "customer_backup",
                 "airgap": "customer_backup"},
    "diagram": {"saas": "saas", "cloud": "cloud", "onprem": "onprem", "airgap": "airgap"},
    "tls": dict.fromkeys(MODELS, "tls12"),
    "training": dict.fromkeys(MODELS, "never"),
    "sso": dict.fromkeys(MODELS, "customer_idp"),
    "pentest": dict.fromkeys(MODELS, "yearly"),
    "baa": dict.fromkeys(MODELS, "signed"),
    "fedramp": dict.fromkeys(MODELS, "not_authorized"),
}

SAYS = {
    "key_holder": {
        "vendor": "We hold the encryption keys.",
        "customer": "You hold the encryption keys.",
    },
    "data_location": {
        "vendor_account": "Data is stored in our cloud account, in the region you pick.",
        "customer_account": "Data stays in your own cloud account.",
        "customer_site": "Data stays in your own data center.",
    },
    "vendor_access": {
        "vendor_approves": "Our on-call lead approves each support session.",
        "customer_approves": "You approve each support session before it opens.",
        "none": "Our staff have no remote access at all.",
    },
    "patching": {
        "vendor": "We patch everything, with no work for you.",
        "vendor_in_window": "We patch the platform in windows you approve. You patch the cluster under it.",
        "customer": "We publish signed releases. Your team installs them.",
        "customer_media": "Your team carries signed releases in on approved media and installs them.",
    },
    "prompts": {
        "vendor_models": "Prompts go to models hosted in our account.",
        "customer_cloud_models": "Prompts go to the model service in your own cloud account.",
        "customer_gpus": "Prompts stay on GPU servers in your own data center.",
    },
    "outbound": {
        "users_only": "Your users reach our address over HTTPS, so your data leaves your network.",
        "metrics": "One outbound HTTPS connection carries health metrics to us.",
        "off": "No outbound connection. Health metrics stay with you.",
    },
    "soc2_scope": {
        "whole_service": "Our SOC 2 Type II report covers the whole running service.",
        "software_and_support": "Our SOC 2 Type II report covers how we build the software and give support. "
                                "Running it in your account falls under your own controls.",
        "software_only": "Our SOC 2 Type II report covers how we build and release the software. "
                         "Running it falls under your own controls.",
    },
    "recovery": {
        "vendor_4h": "We back up every hour and restore within 4 hours.",
        "customer_snapshots": "Backups are snapshots in your account. You start a restore, with our runbook.",
        "customer_backup": "Your own backup system covers the platform. We supply and test the restore runbook.",
    },
    "diagram": {
        "saas": "Network diagram and port list for single-tenant SaaS.",
        "cloud": "Network diagram and port list for a customer cloud account.",
        "onprem": "Network diagram and port list for an on-premises cluster.",
        "airgap": "Network diagram and transfer steps for an air-gapped cluster.",
    },
    "tls": {"tls12": "All traffic uses TLS 1.2 or newer."},
    "training": {"never": "We never train models on customer data."},
    "sso": {"customer_idp": "Sign-in uses your identity provider over SAML or OpenID Connect."},
    "pentest": {"yearly": "An outside firm tests the platform every year. The summary letter is attached."},
    "baa": {"signed": "We sign a business associate agreement before any patient data is loaded."},
    "fedramp": {
        "not_authorized": "We are not FedRAMP authorized today.",
        "authorized": "The platform is FedRAMP authorized.",
    },
}

# topic -> short name, question, facts an answer must state, owning team, working days for a new answer,
# and how old an approved answer may be
TOPICS = {
    "keys": ("Encryption keys", "Who holds the encryption keys, and can you read our data without us?",
             ["key_holder"], "Security", 2, None),
    "access": ("Vendor access", "How do your engineers get into our environment, and who approves it?",
               ["vendor_access"], "Security", 1, None),
    "prompts": ("Model hosting", "Where are the models hosted, and where do our prompts go?",
                ["prompts"], "Infrastructure", 1, None),
    "outbound": ("Outbound connections", "Which outbound connections do we have to open?",
                 ["outbound"], "Infrastructure", 1, None),
    "patching": ("Patching", "Who applies security patches, and how fast?",
                 ["patching"], "Infrastructure", 1, None),
    "soc2": ("SOC 2 scope", "Does your SOC 2 report cover the service as we will run it?",
             ["soc2_scope"], "Compliance", 1, None),
    "backup": ("Backup and recovery", "What are your recovery time and backup schedule?",
               ["recovery"], "Infrastructure", 3, None),
    "pentest": ("Penetration test", "Provide the summary of a penetration test from the last 12 months.",
                ["pentest"], "Security", 1, 365),
    "tls": ("Encryption in transit", "Is data encrypted in transit?", ["tls"], "Security", 1, None),
    "training": ("Training on customer data", "Is our data used to train models?", ["training"], "Compliance", 1,
                 None),
    "sso": ("Single sign-on", "Can our staff sign in with our own identity provider?", ["sso"], "Security", 1, None),
    "baa": ("Business associate agreement", "Will you sign a HIPAA business associate agreement?", ["baa"],
            "Compliance", 1, None),
    "residency": ("Data residency", "Where is our data stored?", ["data_location"], "Compliance", 1, None),
    "diagram": ("Network diagram", "Send a network diagram with ports for our set-up.", ["diagram"],
                "Infrastructure", 2, None),
    "fedramp": ("FedRAMP", "Are you FedRAMP authorized?", ["fedramp"], "Compliance", 2, None),
}

# id, topic, text, claimed facts, approved on. The first entry per topic is the standard first-pass draft.
LIBRARY = [
    ("keys-std", "keys", ("All data is encrypted with AES-256. We hold the keys in our key service and rotate them "
     "every 90 days."), {"key_holder": "vendor"}, date(2026, 9, 14)),
    ("keys-own", "keys", ("All data is encrypted with AES-256. You hold the keys in your own key service. If you revoke "
     "a key, we can no longer read the data."), {"key_holder": "customer"}, date(2026, 11, 3)),
    ("access-std", "access", ("Only on-call engineers can open a support session. Our on-call lead approves it and it "
     "closes after 60 minutes."), {"vendor_access": "vendor_approves"}, date(2026, 9, 14)),
    ("access-own", "access", ("Our engineers have no standing access. You approve each support session, you can watch "
     "it, and it closes after 60 minutes."), {"vendor_access": "customer_approves"}, date(2026, 11, 3)),
    ("prompts-std", "prompts", "Models run on GPUs in our account. Prompts and answers stay inside your tenant there.",
     {"prompts": "vendor_models"}, date(2026, 10, 6)),
    ("prompts-cloud", "prompts", ("Models are called through the model service in your own cloud account. Prompts do not "
     "reach our account."), {"prompts": "customer_cloud_models"}, date(2026, 11, 20)),
    ("prompts-gpu", "prompts", "Open-weight models run on GPU servers in your data center. Prompts do not leave them.",
     {"prompts": "customer_gpus"}, date(2026, 12, 8)),
    ("outbound-std", "outbound", "Only HTTPS from your users to our address.", {"outbound": "users_only"},
     date(2026, 9, 14)),
    ("outbound-cloud", "outbound", ("One: HTTPS to our monitoring address, for health metrics. It carries no prompts and "
     "no customer data."), {"outbound": "metrics"}, date(2026, 11, 20)),
    ("patching-std", "patching", ("We patch the whole stack. Critical patches are in place within 7 days, with no work "
     "for you."), {"patching": "vendor"}, date(2026, 9, 14)),
    ("patching-cloud", "patching", ("We patch the platform within 7 days for critical issues, in windows you approve. "
     "Your team patches the Kubernetes cluster under it."), {"patching": "vendor_in_window"}, date(2026, 11, 20)),
    ("patching-onprem", "patching", ("We publish a signed release within 7 days for critical issues. Your team installs "
     "it."), {"patching": "customer"}, date(2026, 12, 8)),
    ("soc2-std", "soc2", "Yes. Our SOC 2 Type II report covers the whole running service.",
     {"soc2_scope": "whole_service"}, date(2026, 10, 30)),
    ("backup-std", "backup", "We back up every hour and restore within 4 hours.", {"recovery": "vendor_4h"},
     date(2026, 9, 14)),
    ("pentest-std", "pentest", "Yes. The summary letter of our last outside test is attached.", {"pentest": "yearly"},
     date(2026, 1, 12)),
    ("tls-std", "tls", "Yes. All traffic uses TLS 1.2 or newer, inside the platform too.", {"tls": "tls12"},
     date(2026, 9, 14)),
    ("training-std", "training", "No. We never train models on customer prompts, files or answers.",
     {"training": "never"}, date(2026, 9, 14)),
    ("sso-std", "sso", "Yes. We support SAML and OpenID Connect, and take roles from your groups.",
     {"sso": "customer_idp"}, date(2026, 9, 14)),
    ("baa-std", "baa", "Yes. We sign one before any patient data is loaded.", {"baa": "signed"}, date(2026, 10, 30)),
    ("residency-std", "residency", "In our cloud account, in the region you pick. It does not leave that region.",
     {"data_location": "vendor_account"}, date(2026, 9, 14)),
    ("residency-cloud", "residency", "In your own cloud account, in the region you run it in.",
     {"data_location": "customer_account"}, date(2026, 11, 20)),
    ("residency-site", "residency", "In your own data center. No copy is kept elsewhere.",
     {"data_location": "customer_site"}, date(2026, 12, 8)),
    ("fedramp-std", "fedramp", "No. We are not FedRAMP authorized today.", {"fedramp": "not_authorized"},
     date(2026, 10, 30)),
]

RULES = {
    "own_keys": ("We hold the encryption keys", "key_holder", {"customer"}),
    "own_place": ("Data stays in an account or building we own", "data_location", {"customer_account", "customer_site"}),
    "own_building": ("Data stays in our own data center", "data_location", {"customer_site"}),
    "support": ("Your engineers can join a session when we ask", "vendor_access",
                {"customer_approves", "vendor_approves"}),
    "no_outbound": ("Nothing leaves our network, not even metrics", "outbound", {"off"}),
    "no_access": ("No remote access for any supplier", "vendor_access", {"none"}),
    "no_patching": ("You do all patching", "patching", {"vendor"}),
}

# rules: (rule, who set it, already in force). promises: (topic, fact, promised value, date).
CUSTOMERS = [
    {"id": "harrow", "name": "Harrow Valley Health", "kind": "Hospital group", "model": "cloud",
     "review": date(2027, 3, 5), "review_name": "CISO and architecture review board",
     "topics": ["keys", "patching", "access", "prompts", "outbound", "soc2", "backup", "pentest", "tls", "training",
                "sso", "baa"],
     "rules": [("own_keys", "CISO", True), ("own_place", "Privacy office", True),
               ("support", "IT operations", True), ("no_outbound", "CISO, this morning", False)],
     "promises": [("patching", "patching", "vendor", date(2027, 2, 12))], "routed": []},
    {"id": "dunmore", "name": "Dunmore Rail", "kind": "Rail operator", "model": "saas",
     "review": date(2027, 3, 4), "review_name": "Architecture review board",
     "topics": ["diagram", "keys", "residency", "soc2", "training", "sso"],
     "rules": [("no_patching", "IT operations", True)], "promises": [], "routed": ["diagram"]},
    {"id": "pellworth", "name": "Pellworth Insurance", "kind": "Insurer", "model": "cloud",
     "review": date(2027, 3, 10), "review_name": "CISO review",
     "topics": ["soc2", "residency", "keys", "pentest", "backup", "training", "tls"],
     "rules": [("own_place", "Privacy office", True), ("own_keys", "CISO", True)], "promises": [], "routed": []},
    {"id": "corvane", "name": "Corvane Bank", "kind": "Regional bank", "model": "onprem",
     "review": date(2027, 3, 11), "review_name": "Third-party risk committee",
     "topics": ["soc2", "prompts", "outbound", "access", "patching", "sso"],
     "rules": [("own_building", "Risk office", True), ("support", "IT operations", True)], "promises": [],
     "routed": ["soc2"]},
    {"id": "lakemont", "name": "Lakemont County", "kind": "County government", "model": "airgap",
     "review": date(2027, 3, 16), "review_name": "Security authorization board",
     "topics": ["fedramp", "access", "patching", "residency", "prompts", "training"],
     "rules": [("own_building", "CISO", True), ("no_access", "CISO", True)],
     "promises": [("fedramp", "fedramp", "authorized", date(2027, 2, 3))], "routed": []},
    {"id": "ostrand", "name": "Ostrand Energy", "kind": "Grid operator", "model": "saas",
     "review": date(2027, 3, 18), "review_name": "Architecture review board",
     "topics": ["keys", "access", "backup", "outbound", "pentest", "tls"],
     "rules": [("own_keys", "CISO, this morning", False)], "promises": [], "routed": []},
]
