"""Shared numbers and rounding. Change them here and nowhere else."""

from decimal import ROUND_HALF_UP, Decimal

VOLUME_DIVISOR = 6000


def round_money(amount):
    """Round an amount of money to cents, half a cent up."""
    return float(Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
