"""The two figures that keep proof and measure apart."""


def upper_limit(runs):
    """After `runs` runs without one success, the true rate may still be this high (95 percent limit)."""
    return 1 - 0.05 ** (1 / runs)


def nothing_seen(rate, tries=20):
    """The chance that `tries` runs show nothing although the attack works with this rate."""
    return (1 - rate) ** tries
