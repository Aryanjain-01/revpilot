"""Display rupee amounts using Indian digit grouping."""
from decimal import Decimal


def indian_amount(value):
    whole, fraction = f"{abs(Decimal(str(value))):.2f}".split(".")
    groups = [whole[-3:]]
    rest = whole[:-3]
    while rest:
        groups.append(rest[-2:])
        rest = rest[:-2]
    return ("-" if value < 0 else "") + ",".join(reversed(groups)) + "." + fraction
