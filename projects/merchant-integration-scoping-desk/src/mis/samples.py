"""Invented merchants. Event times are hours since the order was placed."""

from __future__ import annotations


def ev(i, order, typ, cents, t):
    return {"id": i, "order": order, "type": typ, "amount_cents": cents, "t_hours": t}


MERCHANTS = [
    {
        "key": "clean", "title": "1. Supplement store, standard checkout",
        "notes": "Hi! We sell sleep supplements on Shopify and use Shopify Payments. Plain one-time orders, we charge at checkout. "
                 "We would like customers to pay with their HSA/FSA card at checkout. Can we be live next week?",
        "events": [ev("e1", "A100", "authorized", 8900, 0), ev("e2", "A100", "captured", 8900, 0.1),
                   ev("e3", "A101", "authorized", 4500, 2), ev("e4", "A101", "captured", 4500, 2.1),
                   ev("e5", "A101", "refunded", 4500, 30)],
        "order_totals": {"A100": 8900, "A101": 4500},
    },
    {
        "key": "split", "title": "2. Subscription brand, split payment",
        "notes": "We run BigCommerce with Stripe. Our replenishment subscription renews every 30 days. Customers have asked to pay "
                 "part of the order with an HSA card plus the remaining balance on another card. We charge at checkout. Our webhook logs look odd, see attached.",
        "events": [ev("s1", "B200", "authorized", 6000, 0), ev("s2", "B200", "authorized", 4000, 0),
                   ev("s3", "B200", "captured", 6000, 0.2), ev("s4", "B200", "captured", 4000, 0.2),
                   ev("s4", "B200", "captured", 4000, 0.2),
                   ev("s6", "B201", "refunded", 2500, 5), ev("s5", "B201", "captured", 2500, 4),
                   ev("s7", "B202", "authorized", 12000, 0), ev("s8", "B202", "captured", 6000, 0.1), ev("s9", "B202", "captured", 5000, 0.1)],
        "order_totals": {"B202": 12000},
    },
    {
        "key": "headless", "title": "3. Headless storefront, charge on shipment",
        "notes": "We built our own storefront in Next.js and talk to Braintree directly. We hold the card when the order is placed and "
                 "only take the money once the box leaves our warehouse, usually 9 days later.",
        "events": [ev("h1", "C300", "authorized", 15900, 0), ev("h2", "C300", "captured", 15900, 216),
                   ev("h3", "C301", "authorized", 7200, 1), ev("h4", "C301", "captured", 7200, 80)],
        "order_totals": {"C300": 15900, "C301": 7200},
    },
]

# (email text, platform, capture): labelled by hand for the rules-only eval
EVAL_NOTES = [
    ("We sell tea on Shopify and charge at checkout.", "shopify", "immediate"),
    ("Our BigCommerce store uses Authorize.net. We charge immediately.", "bigcommerce", "immediate"),
    ("Shopify Plus store, we authorize now and capture on ship.", "shopify", "on_ship"),
    ("We have a custom checkout built by an agency, charge when it ships.", "custom", "on_ship"),
    ("BigCommerce, Stripe, capture on ship for pre-orders.", "bigcommerce", "on_ship"),
    ("Our own checkout talks to Adyen, charge right away.", "custom", "immediate"),
    ("We run a headless storefront we wrote ourselves and bill when the parcel is dispatched.", "custom", "on_ship"),
    ("Our shop is hosted by an agency, I am not sure what it runs on.", "unknown", "unknown"),
    ("We take payment at the moment the customer clicks buy, on a cart we coded in-house.", "custom", "immediate"),
    ("Shopify store, nothing special.", "shopify", "unknown"),
    ("We are on BigCommerce; the card is only charged after warehouse pick-up.", "bigcommerce", "on_ship"),
    ("Storefront on Shopify with PayPal; charge at checkout.", "shopify", "immediate"),
]

# Labelled replay logs: (events, order_totals, gateway, expected finding codes)
EVAL_LOGS = [
    (MERCHANTS[0]["events"], MERCHANTS[0]["order_totals"], "shopify_payments", set()),
    (MERCHANTS[1]["events"], MERCHANTS[1]["order_totals"], "stripe",
     {"duplicate_delivery", "refund_before_capture", "capture_without_auth", "out_of_order", "total_mismatch"}),
    (MERCHANTS[2]["events"], MERCHANTS[2]["order_totals"], "braintree", {"auth_expired"}),
    ([ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 100, 1), ev("c", "X", "refunded", 150, 2)], {}, "stripe", {"over_refund"}),
    ([ev("a", "X", "captured", 100, 1)], {}, "stripe", {"capture_without_auth"}),
    ([ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 120, 1)], {}, "stripe", {"over_capture"}),
    ([ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 100, 100)], {}, "authorizenet", set()),
    ([ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 100, 100)], {}, "paypal", {"auth_expired"}),
]
