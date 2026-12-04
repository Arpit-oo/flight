"""Discount tiers."""

TIERS = {"bronze": 0.0, "silver": 0.05, "gold": 0.10}


def discount_rate(tier, subtotal):
    """Return fraction of subtotal to remove."""
    base = TIERS.get(tier, 0.0)
    if subtotal >= 100:
        base += 0.05
    return base
