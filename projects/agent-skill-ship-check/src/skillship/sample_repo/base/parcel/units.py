"""Shared numbers and rounding. Change them here and nowhere else."""

VOLUME_DIVISOR = 5000


def round_money(amount):
    """Round an amount of money to cents."""
    return round(amount + 0.0, 2)
