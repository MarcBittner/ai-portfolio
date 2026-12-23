"""Invented partners: each has its own back-end shape, auth scheme, knowledge articles and starting connector config."""
import base64

SIGNATURE_PAYLOADS = ("body", "timestamp.body")
AUTH_SCHEMES = ("bearer", "api_key", "basic")
MAPPED = ("customer_id", "customer_name", "order_owner", "order_status", "order_total", "order_item")

PARTNERS = {
    "harbor": {
        "name": "Harbor Outfitters",
        "trade": "outdoor gear shop",
        "auth": "bearer",
        "secret": "sandbox-harbor-token",
        "webhook_secret": "sandbox-harbor-webhook",
        "signature_payload": "body",
        "refund_policy": 150,
        "shape": {"customer_id": "id", "customer_name": "name", "order_owner": "customer", "order_status": "status",
                  "order_total": "total", "order_item": "item"},
        "customers": {"+1-202-555-0111": ("C-100", "Dana"), "+1-202-555-0112": ("C-101", "Ravi")},
        "orders": {"H-5001": ("C-100", "shipped", 89.0, "trail jacket"),
                   "H-5002": ("C-100", "delivered", 420.0, "four-season tent"),
                   "H-5003": ("C-101", "processing", 60.0, "headlamp")},
        "articles": {
            "Returns": "You have 30 days from delivery to return unused gear. Return shipping is free.",
            "Refunds": "Refunds up to $150 are issued automatically. Larger refunds are approved by a person.",
            "Warranty": "Tents and packs carry a two year warranty against faults in materials.",
        },
        "start": {"auth_scheme": "api_key"},
    },
    "juniper": {
        "name": "Juniper Home",
        "trade": "furniture store",
        "auth": "api_key",
        "secret": "sandbox-juniper-key",
        "webhook_secret": "sandbox-juniper-webhook",
        "signature_payload": "timestamp.body",
        "refund_policy": 100,
        "shape": {"customer_id": "contact.ref", "customer_name": "contact.first_name", "order_owner": "buyer_ref",
                  "order_status": "fulfilment.state", "order_total": "amounts.gross", "order_item": "line.title"},
        "customers": {"+1-202-555-0121": ("JH-7", "Morgan"), "+1-202-555-0122": ("JH-8", "Lee")},
        "orders": {"J-8801": ("JH-7", "out for delivery", 75.0, "floor lamp"),
                   "J-8802": ("JH-7", "delivered", 990.0, "oak dining table"),
                   "J-8803": ("JH-8", "backordered", 240.0, "armchair")},
        "articles": {
            "Returns": "Furniture can be returned within 14 days of delivery. A collection fee of $29 applies.",
            "Refunds": "Refunds up to $100 are issued automatically. Larger refunds are approved by a person.",
            "Assembly": "Assembly can be booked for any weekday after the delivery date.",
        },
        "start": {"order_status": "status", "order_total": "total"},
    },
    "tideline": {
        "name": "Tideline Tickets",
        "trade": "event ticket seller",
        "auth": "basic",
        "secret": "sandbox:tideline-password",
        "webhook_secret": "sandbox-tideline-webhook",
        "signature_payload": "timestamp.body",
        "refund_policy": 80,
        "shape": {"customer_id": "account_id", "customer_name": "given_name", "order_owner": "account_id",
                  "order_status": "state", "order_total": "paid", "order_item": "event"},
        "customers": {"+1-202-555-0131": ("T-31", "Sam"), "+1-202-555-0132": ("T-32", "Ines")},
        "orders": {"T-2001": ("T-31", "confirmed", 45.0, "harbor lights concert"),
                   "T-2002": ("T-31", "confirmed", 310.0, "weekend festival pass"),
                   "T-2003": ("T-32", "cancelled", 55.0, "comedy night")},
        "articles": {
            "Returns": "Tickets can be returned for a refund until 48 hours before the event starts.",
            "Refunds": "Refunds up to $80 are issued automatically. Larger refunds are approved by a person.",
            "Entry": "Doors open one hour before the event. Bring the ticket on your phone.",
        },
        "start": {"signature_payload": "body", "refund_limit": 500},
    },
}


def correct_config(pid: str) -> dict:
    p = PARTNERS[pid]
    return {"auth_scheme": p["auth"], "refund_limit": p["refund_policy"], "signature_payload": p["signature_payload"],
            "handoff_queue": "support-tier-2", **p["shape"]}


def starting_config(pid: str) -> dict:
    return {**correct_config(pid), **PARTNERS[pid]["start"]}


def auth_header(scheme: str, secret: str) -> dict:
    if scheme == "bearer":
        return {"authorization": f"Bearer {secret}"}
    if scheme == "api_key":
        return {"x-api-key": secret}
    return {"authorization": "Basic " + base64.b64encode(secret.encode()).decode()}
