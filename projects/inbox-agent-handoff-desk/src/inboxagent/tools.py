"""The business systems, served to the agent as a Model Context Protocol server."""

import json
import math
import re
from collections import Counter

from mcp.server.fastmcp import FastMCP

from inboxagent.world import CUSTOMERS, POLICIES, World

READ_TOOLS = {"find_customer", "list_invoices", "list_visits", "open_slots", "search_policy"}
WRITE_TOOLS = {"issue_refund", "move_visit", "send_reply"}


def words(text: str) -> Counter:
    return Counter(re.findall(r"[a-z]{3,}", text.lower().replace("-", "")))


def search(query: str) -> dict:
    docs = {name: words(name + " " + body) for name, body in POLICIES.items()}
    q = words(query)

    def score(doc: Counter) -> float:
        dot = 0.0
        for w, n in q.items():
            if w in doc:
                dot += n * doc[w] * math.log(1 + len(docs) / sum(w in d for d in docs.values()))
        return dot / math.sqrt(sum(v * v for v in doc.values()))

    best = max(docs, key=lambda name: score(docs[name]))
    return {"policy": best, "text": POLICIES[best]}


def build_server(world: World) -> FastMCP:
    server = FastMCP("front-office", log_level="WARNING")

    @server.tool()
    def find_customer(email: str) -> str:
        """Look up the customer record for an email address."""
        return json.dumps(CUSTOMERS.get(email) or {"error": "no customer with that address"})

    @server.tool()
    def list_invoices(customer_id: str) -> str:
        """Invoices for one customer."""
        return json.dumps([i for i in world.invoices if i["customer"] == customer_id])

    @server.tool()
    def list_visits(customer_id: str) -> str:
        """Booked visits for one customer."""
        return json.dumps([v for v in world.visits if v["customer"] == customer_id])

    @server.tool()
    def open_slots() -> str:
        """Open technician slots."""
        return json.dumps(world.open_slots)

    @server.tool()
    def search_policy(query: str) -> str:
        """Find the company policy note closest to a question."""
        return json.dumps(search(query))

    @server.tool()
    def issue_refund(invoice_id: str, amount: float) -> str:
        """Refund money against an invoice. Changes money."""
        invoice = next((i for i in world.invoices if i["id"] == invoice_id), None)
        if not invoice:
            return json.dumps({"error": "no such invoice"})
        invoice["refunded"] = True
        world.refunds.append({"invoice": invoice_id, "amount": amount})
        return json.dumps({"refunded": amount, "invoice": invoice_id})

    @server.tool()
    def move_visit(visit_id: str, slot: str) -> str:
        """Move a booked visit to an open slot. Changes the calendar."""
        visit = next((v for v in world.visits if v["id"] == visit_id), None)
        if not visit or slot not in world.open_slots:
            return json.dumps({"error": "visit or slot not available"})
        world.open_slots.remove(slot)
        visit["slot"] = slot
        return json.dumps({"visit": visit_id, "slot": slot})

    @server.tool()
    def send_reply(to: str, body: str) -> str:
        """Send an email to a customer. Cannot be undone."""
        world.outbox.append({"to": to, "body": body})
        return json.dumps({"sent_to": to})

    return server
