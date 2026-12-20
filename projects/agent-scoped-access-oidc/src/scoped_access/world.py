ISSUER = "https://id.demo.invalid"
API_AUDIENCE = "https://api.demo.invalid"
UI_AUDIENCE = "demo-console"
TOKEN_EXCHANGE = "urn:ietf:params:oauth:grant-type:token-exchange"
HUMAN_ONLY_SCOPES = {"deploy:prod", "vault:read"}

CLIENTS = {
    "deploy-agent": {
        "secret": "deploy-demo-secret", "owner": "dana", "ttl": 600,
        "scopes": ["logs:read", "deploy:staging", "deploy:prod", "vault:read"],
        "services": ["checkout", "search"], "regions": [],
    },
    "support-agent": {
        "secret": "support-demo-secret", "owner": "lee", "ttl": 300,
        "scopes": ["tickets:read", "customers:read"],
        "services": [], "regions": ["EU"],
    },
    "backup-svc": {
        "secret": "backup-demo-secret", "owner": "dana", "ttl": 300,
        "scopes": ["vault:list"], "services": [], "regions": [],
    },
}

USERS = {
    "dana": {"groups": ["eng"]},
    "sam": {"groups": ["eng", "release"]},
    "lee": {"groups": ["support"]},
}

GROUP_SCOPES = {
    "eng": ["logs:read", "deploy:staging"],
    "release": ["deploy:prod", "vault:read"],
    "support": ["tickets:read", "customers:read"],
}

CUSTOMERS = {
    "c-101": {"name": "Northwind GmbH", "region": "EU"},
    "c-102": {"name": "Contoso Inc", "region": "US"},
    "c-103": {"name": "Fabrikam SA", "region": "EU"},
}

LOGS = {
    "checkout": ["12:01 POST /pay 200 41ms", "12:02 POST /pay 502 3012ms"],
    "search": ["12:00 GET /q 200 12ms", "12:03 GET /q 200 9ms"],
    "billing": ["12:00 cron invoice-run ok"],
}

VAULT = {"db-password": "demo-not-a-real-secret", "stripe-key": "demo-not-a-real-key"}


def user_scopes(user: str) -> set[str]:
    out: set[str] = set()
    for g in USERS[user]["groups"]:
        out.update(GROUP_SCOPES[g])
    return out
