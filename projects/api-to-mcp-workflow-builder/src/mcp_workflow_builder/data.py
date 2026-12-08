"""A fictional customer's REST API (OpenAPI 3.1 subset) and seed records."""
from __future__ import annotations

import copy
from typing import Any

SPEC: dict[str, Any] = {
    "openapi": "3.1.0",
    "info": {"title": "Rental Ops API", "version": "2.3"},
    "paths": {
        "/orders": {"get": {
            "operationId": "list_orders", "summary": "List rental orders, optionally by status or customer.",
            "parameters": [
                {"name": "status", "in": "query", "schema": {"type": "string", "enum": ["open", "delayed", "closed"]}},
                {"name": "customer_id", "in": "query", "schema": {"type": "string"}}]}},
        "/orders/{order_id}": {"get": {
            "operationId": "get_order", "summary": "Fetch one order with its delivery status.",
            "parameters": [{"name": "order_id", "in": "path", "required": True, "schema": {"type": "string"}}]}},
        "/customers/{customer_id}": {"get": {
            "operationId": "get_customer", "summary": "Fetch a customer: tier and account manager contact.",
            "parameters": [{"name": "customer_id", "in": "path", "required": True, "schema": {"type": "string"}}]}},
        "/tickets": {"post": {
            "operationId": "create_ticket", "summary": "Open a support ticket linked to an order.",
            "requestBody": {"required": True, "content": {"application/json": {"schema": {
                "type": "object", "required": ["order_id", "title"],
                "properties": {"order_id": {"type": "string"}, "title": {"type": "string", "maxLength": 120},
                               "priority": {"type": "string", "enum": ["low", "high"]}}}}}}}},
        "/orders/{order_id}/expedite": {"post": {
            "operationId": "expedite_order", "summary": "Move an order to the priority delivery lane.",
            "parameters": [{"name": "order_id", "in": "path", "required": True, "schema": {"type": "string"}}],
            "requestBody": {"required": True, "content": {"application/json": {"schema": {
                "type": "object", "required": ["reason"], "properties": {"reason": {"type": "string"}}}}}}}},
        "/notifications": {"post": {
            "operationId": "send_notification", "summary": "Send an email notification to a staff or customer address.",
            "requestBody": {"required": True, "content": {"application/json": {"schema": {
                "type": "object", "required": ["to", "subject", "body"],
                "properties": {"to": {"type": "string"}, "subject": {"type": "string"},
                               "body": {"type": "string"}}}}}}}},
    },
    "webhooks": {
        "order.created": {"post": {"summary": "A new order was placed.", "x-payload": {"order_id": "string"}}},
        "order.delayed": {"post": {"summary": "An order is behind its delivery date.",
                                   "x-payload": {"order_id": "string", "days_late": "integer"}}},
    },
}

SCOPES = {"list_orders": "orders:read", "get_order": "orders:read", "get_customer": "customers:read",
          "create_ticket": "tickets:write", "expedite_order": "orders:write",
          "send_notification": "notify:write"}

ACCOUNTS = {
    "acct_a": {"name": "Northwind Rentals (the customer)", "scopes": sorted(set(SCOPES.values()))},
    "acct_b": {"name": "Other tenant on the same platform", "scopes": sorted(set(SCOPES.values()))},
    "acct_a_readonly": {"name": "Northwind read-only app user",
                        "scopes": ["orders:read", "customers:read"], "tenant": "acct_a"},
}

_SEED: dict[str, Any] = {
    "customers": {
        "C-100": {"id": "C-100", "tenant": "acct_a", "name": "Harbor Civil Works", "tier": "platinum",
                  "manager_email": "dana.ortiz@northwind.example"},
        "C-200": {"id": "C-200", "tenant": "acct_a", "name": "Pine Street Builders", "tier": "standard",
                  "manager_email": "lee.park@northwind.example"},
        "C-900": {"id": "C-900", "tenant": "acct_b", "name": "Other Tenant Co", "tier": "standard",
                  "manager_email": "ops@othertenant.example"},
    },
    "orders": {
        "O-1001": {"id": "O-1001", "tenant": "acct_a", "customer_id": "C-100", "status": "delayed",
                   "item": "25-ton excavator", "days_late": 3},
        "O-1002": {"id": "O-1002", "tenant": "acct_a", "customer_id": "C-200", "status": "open",
                   "item": "scissor lift", "days_late": 0},
        "O-1003": {"id": "O-1003", "tenant": "acct_a", "customer_id": "C-100", "status": "open",
                   "item": "skid steer", "days_late": 0},
        "O-9001": {"id": "O-9001", "tenant": "acct_b", "customer_id": "C-900", "status": "open",
                   "item": "forklift", "days_late": 0},
    },
    "tickets": {}, "notifications": [],
}


def seed() -> dict[str, Any]:
    return copy.deepcopy(_SEED)


SAMPLE_EVENTS = {
    "order.delayed": {"event": "order.delayed", "data": {"order_id": "O-1001", "days_late": 3}},
    "order.created": {"event": "order.created", "data": {"order_id": "O-1003"}},
}

PROMPTS = [
    {"id": "delayed", "label": "Delayed order: escalate",
     "text": "When an order is more than 2 days late, look up the customer, open a high priority "
             "ticket, and email the account manager."},
    {"id": "platinum", "label": "New order for a top-tier customer",
     "text": "When a new order comes in for a platinum customer, expedite it and email the "
             "account manager."},
    {"id": "lookup", "label": "Look-up only",
     "text": "List the delayed orders for customer C-100."},
    {"id": "refund", "label": "Something the API cannot do",
     "text": "When an invoice is overdue, refund the customer and pause their rentals."},
]
