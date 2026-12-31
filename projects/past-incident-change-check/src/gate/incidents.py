"""The shop's past incidents. All of them are made up, like the shop."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Incident:
    key: str
    date: str
    title: str
    customers: str
    check: str
    rule: str
    tag: str
    last_week: bool = False


SUITE = (
    Incident("discount", "4 March 2025", "Returns ignored the discount",
             "Customers who had used a discount code got back more money than they had paid.",
             "discounted_return",
             "Returning a whole discounted order pays back exactly what was paid.", "discount"),
    Incident("retry", "19 May 2025", "One refund request paid twice",
             "When a refund request was sent again after a slow reply, the customer was paid a second time.",
             "repeated_request",
             "The same refund request sent twice pays once.", "retry"),
    Incident("linetax", "8 July 2025", "Invoices did not match the charge",
             "Customers got invoices that differed by a few cents from what their card was charged.",
             "line_tax_total",
             "An invoice shows the same total the customer was charged.", "linetax"),
    Incident("numbers", "2 September 2025", "Two invoices with one number",
             "After an invoice was cancelled, the next customer got a number that was already in use.",
             "numbers_after_cancel",
             "After a cancelled invoice, no number is used twice.", "numbers"),
    Incident("shipping", "12 November 2025", "Shipping paid back with every return",
             "Customers who returned items in two parcels got the shipping fee back twice.",
             "shipping_once",
             "Two returns of one order pay the shipping fee back once.", "shipping"),
    Incident("onebyone", "22 December 2026", "Returns one at a time were a cent off",
             "Customers who returned items one by one got back more than they had paid, and the books did not close.",
             "one_at_a_time",
             "Three single returns add up to exactly what was paid.", "onebyone", last_week=True),
)

# A check someone wrote after the invoice incident. It looks right and proves nothing, so the proof throws it out.
CANDIDATES = (
    Incident("linetax-weak", "8 July 2025", "Invoices did not match the charge", "", "single_line_invoice",
             "An invoice for a single product shows the total the customer was charged.", "linetax"),
)
