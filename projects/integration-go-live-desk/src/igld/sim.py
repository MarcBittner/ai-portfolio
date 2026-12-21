"""Simulated customer systems and the event streams they produce. Deterministic, no network."""

import hashlib
import hmac

SECRET = b"demo-shared-webhook-secret"

SYSTEMS = {
    "ecommerce": {"name": "E-commerce storefront", "proto": "GraphQL", "role": "orders in"},
    "oms": {"name": "Order management (OMS)", "proto": "Webhook", "role": "order lifecycle events"},
    "erp": {"name": "ERP", "proto": "REST", "role": "sales orders and invoices"},
    "inventory": {"name": "Inventory", "proto": "REST", "role": "stock reservation"},
    "tms": {"name": "Transport management (TMS)", "proto": "REST", "role": "shipments"},
    "crm": {"name": "CRM", "proto": "REST", "role": "account and contact sync"},
    "hr": {"name": "HR system", "proto": "REST", "role": "user provisioning"},
}

CUSTOMERS = {
    "retailer": {
        "name": "Omnichannel retailer",
        "systems": ["ecommerce", "oms", "erp", "inventory", "tms"],
        "go_live": "Black Friday freeze in 5 weeks",
        "handoff": ["Signed SOW: order-to-cash automation", "Sandbox tenants for OMS and ERP", "No staging TMS yet"],
    },
    "distributor": {
        "name": "Industrial distributor",
        "systems": ["oms", "erp", "inventory", "tms", "crm"],
        "go_live": "ERP migration cutover on the 1st",
        "handoff": ["Legacy SOAP bridge to ERP stays on", "Okta for staff, Entra ID for the partner portal", "CRM owner not named"],
    },
    "services": {
        "name": "Field-services group",
        "systems": ["crm", "hr", "erp"],
        "go_live": "Two regions, phased",
        "handoff": ["HR is the source of truth for users", "SAML SSO is mandatory", "ERP rate limit 60 calls per minute"],
    },
}

IDP_CASES = {
    "okta-saml-ok": {
        "label": "Okta SAML, valid", "kind": "saml",
        "assertion": {"issuer": "https://idp.example/okta", "audience": "urn:igld:sp", "not_after_min": 45, "groups": ["delivery-admin"]},
    },
    "saml-cert-expired": {
        "label": "Okta SAML, signing certificate expired", "kind": "saml",
        "assertion": {"issuer": "https://idp.example/okta", "audience": "urn:igld:sp", "not_after_min": -3, "groups": ["delivery-admin"]},
    },
    "entra-oauth-ok": {
        "label": "Entra ID OAuth client credentials, valid", "kind": "oauth",
        "token": {"aud": "api://igld", "scope": "orders.read orders.write", "exp_min": 50},
    },
    "oauth-missing-scope": {
        "label": "Entra ID OAuth, token lacks orders.write", "kind": "oauth",
        "token": {"aud": "api://igld", "scope": "orders.read", "exp_min": 50},
    },
}

SCENARIOS = {
    "clean": "Ten orders, every system healthy.",
    "duplicates": "The OMS replays three webhooks after a timeout.",
    "out-of-order": "Shipment events arrive before their order is created.",
    "tampered": "One webhook is signed with the wrong secret.",
    "schema-drift": "A storefront release drops the currency field on two orders.",
    "erp-outage": "The ERP answers 503 and 429 for a while, then recovers.",
}


def sign(body: str, secret: bytes = SECRET) -> str:
    return hmac.new(secret, body.encode(), hashlib.sha256).hexdigest()


def _order(i: int) -> dict:
    return {"id": f"ORD-{1000 + i}", "sku": ("A-100", "B-220", "C-310")[i % 3], "qty": 1 + i % 4,
            "total": round(19.5 * (1 + i % 4) + i, 2), "currency": "USD", "customer": f"cust-{i % 4}"}


def events(scenario: str) -> list[dict]:
    """Events as the OMS would deliver them: id, order, seq, type, payload, signature."""
    evs: list[dict] = []
    n = 10
    for i in range(n):
        o = _order(i)
        evs.append({"id": f"evt-{i}-c", "order": o["id"], "seq": 1, "type": "order.created", "payload": o})
        evs.append({"id": f"evt-{i}-s", "order": o["id"], "seq": 2, "type": "shipment.created",
                    "payload": {"order": o["id"], "carrier": "ground", "weight_kg": 1.5 * o["qty"]}})
    if scenario == "duplicates":
        evs += [dict(evs[k]) for k in (0, 2, 5)]
    elif scenario == "out-of-order":
        for k in (0, 4, 8):
            evs[2 * k], evs[2 * k + 1] = evs[2 * k + 1], evs[2 * k]
    elif scenario == "schema-drift":
        for k in (3, 7):
            evs[2 * k] = {**evs[2 * k], "payload": {x: y for x, y in evs[2 * k]["payload"].items() if x != "currency"}}
    for e in evs:
        e["sig"] = sign(f"{e['id']}|{e['order']}|{e['seq']}|{e['type']}")
    if scenario == "tampered":
        evs[6]["sig"] = sign("x", b"wrong-secret")
    return evs
