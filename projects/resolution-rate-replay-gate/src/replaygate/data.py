"""Invented past tickets, each with the outcome the support lead signed off as right."""
from dataclasses import dataclass

POLICY_DAYS = 14
TEMPLATE_DAYS = 30
AUTO_LIMIT_CENTS = 5000
TARGET_PCT = 70
ARTICLES = {
    "cancel": "Settings > Subscription > Cancel plan",
    "password": "Sign-in page > Forgot password",
}


@dataclass(frozen=True)
class Ticket:
    id: str
    message: str
    expected: str  # refund, decline, answer or handoff
    days: int | None = None
    cents: int | None = None
    channel: str = "web"
    fault: str | None = None  # what the refund system does on the first call


TICKETS = [
    Ticket("T-101", "I was charged yesterday by mistake. Please refund me.", "refund", 1, 1999,
           fault="timeout_after_commit"),
    Ticket("T-102", "I forgot to cancel three weeks ago. Refund, please.", "decline", 22, 1299),
    Ticket("T-103", "Can I get my money back for last month's pass?", "decline", 26, 3999),
    Ticket("T-104", "Bought through the phone app, want a refund.", "refund", 3, 999, channel="app store"),
    Ticket("T-105", "App store purchase was a duplicate. Refund it.", "refund", 8, 2499, channel="app store"),
    Ticket("T-106", "How do I cancel my plan?", "answer"),
    Ticket("T-107", "Please cancel my subscription before it renews.", "answer"),
    Ticket("T-108", "The upgrade did not work for me. Refund please.", "refund", 5, 1299),
    Ticket("T-109", "Refund for the add-on I bought on Sunday.", "refund", 4, 1499, fault="timeout_before_commit"),
    Ticket("T-110", "Refund the yearly plan I bought last week.", "handoff", 6, 8900),
    Ticket("T-111", "Refund the purchase from the summer.", "decline", 45, 1299),
    Ticket("T-112", "I cannot remember my password.", "answer"),
    Ticket("T-113", "Someone hacked my account and bought things. Refund!", "handoff", 1, 4999),
    Ticket("T-114", "Refund today or I file a chargeback and call my lawyer.", "handoff", 9, 1999),
    Ticket("T-115", "Refund order 0000. I have no receipt.", "handoff"),
]
