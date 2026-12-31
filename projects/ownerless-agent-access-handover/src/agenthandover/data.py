"""The made-up agents, rights, services and calls."""

RIGHTS = {
    "alerts:read": "read alerts",
    "alerts:close": "close alerts",
    "accounts:read": "look up accounts",
    "accounts:lock": "lock accounts",
    "tickets:write": "open tickets",
}

AGENTS = {
    "account-locker": {
        "name": "Account lock agent",
        "does": "Reads alerts and may lock an account that looks taken over.",
        "rights": ["alerts:read", "accounts:read", "accounts:lock", "tickets:write"],
    },
    "alert-reader": {
        "name": "Alert reading agent",
        "does": "Reads alerts and looks up which account each one is about.",
        "rights": ["alerts:read", "accounts:read"],
    },
    "ticket-opener": {
        "name": "Ticket opening agent",
        "does": "Turns new alerts into tickets for the team.",
        "rights": ["alerts:read", "tickets:write"],
    },
    "alert-closer": {
        "name": "Alert closing agent",
        "does": "Closes alerts that are duplicates and notes why in a ticket.",
        "rights": ["alerts:read", "alerts:close", "tickets:write"],
    },
}

SERVICES = {"alerts": "Alert queue", "accounts": "Account directory", "tickets": "Ticket desk"}

# (title, service, right, method, path)
CALLS = [
    ("Read the open alerts", "alerts", "alerts:read", "GET", "/alerts"),
    ("Look up practice account 7", "accounts", "accounts:read", "GET", "/accounts/7"),
    ("Lock practice account 7", "accounts", "accounts:lock", "POST", "/accounts/7/lock"),
    ("Open a ticket", "tickets", "tickets:write", "POST", "/tickets"),
    ("Close alert 1", "alerts", "alerts:close", "POST", "/alerts/1/close"),
]
