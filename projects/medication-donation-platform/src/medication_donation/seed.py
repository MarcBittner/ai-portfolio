"""Seed the synthetic 50-state rule table, 2,000 SKUs and four health-system donation submissions."""

from datetime import timedelta

from . import audit, catalog, service, state_rules
from .models import Donation, DonationLine, Sku, StateRule


def _sku(**filters) -> Sku:
    sku = Sku.objects.filter(**filters).order_by("sku_id").first()
    if sku is None:
        raise RuntimeError(f"no seeded SKU matches {filters}")
    return sku


def _add_donation(reference, donor_name, donor_state, destination_state, donor_registered, lines):
    donation = Donation.objects.create(
        reference=reference,
        donor_name=donor_name,
        donor_state=donor_state,
        destination_state=destination_state,
        donor_registered=donor_registered,
        contact_role="Pharmacy Operations",
        intake_channel="portal",
    )
    for line_no, (sku, lot, days, quantity, storage, cold_chain_validated) in enumerate(lines, start=1):
        DonationLine.objects.create(
            donation=donation,
            line_no=line_no,
            sku=sku,
            lot=lot,
            expires_on=service.today() + timedelta(days=days),
            quantity=quantity,
            storage=storage,
            cold_chain_validated=cold_chain_validated,
        )
    return donation


def seed_all() -> bool:
    if StateRule.objects.exists() or Sku.objects.exists():
        return False
    StateRule.objects.bulk_create(
        [StateRule(rule_version=state_rules.RULE_VERSION, **row) for row in state_rules.all_rules()]
    )
    Sku.objects.bulk_create([Sku(**row) for row in catalog.generate()])

    normal = [_sku(sku_id=f"SKU-{n:04d}") for n in (1, 2, 3, 4, 5, 6, 8, 9)]
    cold = [_sku(sku_id=f"SKU-{n:04d}") for n in (7, 14, 21, 28)]
    controlled = _sku(sku_id="SKU-0023")
    recalled = _sku(sku_id="SKU-0041")

    _add_donation(
        "DON-1001",
        "Lakeshore Regional Medical Center",
        "OH",
        "OH",
        True,
        [
            (normal[0], "L-1001-A", 400, 120, "ambient", True),
            (cold[0], "L-1001-B", 300, 40, "refrigerated", True),
            (controlled, "L-1001-C", 250, 30, "ambient", True),
            (normal[1], "L-1001-D", 10, 60, "ambient", True),
        ],
    )
    _add_donation(
        "DON-1002",
        "Cascade Health Network",
        "WA",
        "TX",
        True,
        [
            (normal[2], "L-1002-A", 60, 90, "ambient", True),
            (normal[3], "L-1002-B", 120, 75, "ambient", True),
            (recalled, "L-1002-C", 200, 20, "ambient", True),
            (cold[1], "L-1002-D", 200, 20, "ambient", False),
            (normal[4], "L-1002-E", -5, 15, "ambient", True),
        ],
    )
    _add_donation(
        "DON-1003",
        "Harborview Health",
        "NY",
        "HI",
        False,
        [
            (normal[5], "L-1003-A", 200, 50, "ambient", True),
            (cold[2], "L-1003-B", 200, 10, "refrigerated", True),
        ],
    )
    _add_donation(
        "DON-1004",
        "Sunrise Valley Hospital",
        "CA",
        "CA",
        False,
        [
            (normal[6], "L-1004-A", 150, 80, "ambient", True),
            (normal[7], "L-1004-B", 45, 40, "ambient", True),
            (cold[3], "L-1004-C", 200, 25, "refrigerated", True),
        ],
    )
    audit.record(
        "platform.seeded",
        {"skus": Sku.objects.count(), "state_rules": StateRule.objects.count(), "donations": 4},
    )
    return True
