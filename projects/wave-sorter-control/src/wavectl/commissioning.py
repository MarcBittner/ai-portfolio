"""Site checkout for a new sorter: send each test telegram and compare the divert command with the drawing."""

from .routing import NO_READ, REJECT, Router

CARRIERS = ("Ground", "Air", "Freight")
DIVERTS = ("D1", "D2", "D3", "D4")
DRAWING = {"Ground": "D1", "Air": "D2", "Freight": "D3"}
AS_LOADED = {"Ground": "D1", "Air": "D3", "Freight": "D2"}
BARCODES = {"PKG-GND-001": "Ground", "PKG-AIR-001": "Air", "PKG-FRT-001": "Freight"}


def make_router(mapping, down=(), flex=None):
    return Router(
        carrier_of=BARCODES.get,
        lanes_for=lambda c: [mapping[c]] + (["D4"] if flex == c else []),
        has_room=lambda lane: lane not in down,
    )


def run_checkout(mapping):
    cases = [
        (f"{c} carton diverts to {DRAWING[c]}", make_router(mapping), code, f"DIVERT|{DRAWING[c]}|{code}")
        for code, c in BARCODES.items()
    ]
    cases += [
        ("Unreadable label goes to reject", make_router(mapping), NO_READ, f"DIVERT|{REJECT}|{NO_READ}"),
        ("Unknown barcode goes to reject", make_router(mapping), "PKG-XXX-999", f"DIVERT|{REJECT}|PKG-XXX-999"),
        ("Air lane jammed, flex lane takes Air", make_router(mapping, down=(mapping["Air"],), flex="Air"),
         "PKG-AIR-001", "DIVERT|D4|PKG-AIR-001"),
    ]
    results = []
    for seq, (name, router, barcode, expected) in enumerate(cases, 1):
        sent = f"SCAN|SC01|{seq}|{barcode}"
        got = router.route(sent)["command"]
        results.append({"name": name, "sent": sent, "expected": expected, "got": got, "passed": got == expected})
    router = make_router(mapping)
    sent = "SCAN|SC01|900|PKG-GND-001"
    router.route(sent)
    second = router.route(sent)["command"]
    results.append({"name": "Resent telegram does not divert twice", "sent": f"{sent} (twice)",
                    "expected": None, "got": second, "passed": second is None})
    return results
