"""One pricing engine for quotes and orders.

A quote and an order must never disagree, so both call `compute_breakdown`. All
values are integer paise; nothing here formats money.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

FEE_CAP_PAISE = 6000
FREE_DISTANCE_KM = 3.0


@dataclass(frozen=True)
class PricingBreakdown:
    item_total_paise: int
    packaging_paise: int
    delivery_fee_paise: int
    platform_fee_paise: int
    food_tax_paise: int
    fee_tax_paise: int
    tax_paise: int
    total_paise: int
    distance_km: float
    minimum_order_paise: int
    shortfall_paise: int
    meets_minimum: bool

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def delivery_fee(
    *,
    base_paise: int,
    per_km_paise: int,
    distance_km: float,
    cap_paise: int = FEE_CAP_PAISE,
    free_distance_km: float = FREE_DISTANCE_KM,
) -> int:
    """Base fee covers the first few kilometres, then per-km, capped, rounded to a rupee."""
    extra_km = max(0.0, distance_km - free_distance_km)
    raw = base_paise + int(extra_km * per_km_paise)
    capped = min(raw, cap_paise)
    return int(round(capped / 100) * 100)


def _pct(amount_paise: int, pct: float) -> int:
    return int(round(amount_paise * pct / 100))


def compute_breakdown(
    *,
    item_total_paise: int,
    packaging_paise: int,
    delivery_fee_paise: int,
    platform_fee_paise: int,
    distance_km: float,
    minimum_order_paise: int,
    gst_food_pct: float,
    gst_fee_pct: float,
) -> PricingBreakdown:
    """Food and packaging carry the food rate; delivery and platform the service rate."""
    if item_total_paise < 0 or packaging_paise < 0 or delivery_fee_paise < 0:
        raise ValueError("money values cannot be negative")

    food_tax = _pct(item_total_paise + packaging_paise, gst_food_pct)
    fee_tax = _pct(delivery_fee_paise + platform_fee_paise, gst_fee_pct)
    tax = food_tax + fee_tax

    total = item_total_paise + packaging_paise + delivery_fee_paise + platform_fee_paise + tax
    shortfall = max(0, minimum_order_paise - item_total_paise)

    return PricingBreakdown(
        item_total_paise=item_total_paise,
        packaging_paise=packaging_paise,
        delivery_fee_paise=delivery_fee_paise,
        platform_fee_paise=platform_fee_paise,
        food_tax_paise=food_tax,
        fee_tax_paise=fee_tax,
        tax_paise=tax,
        total_paise=total,
        distance_km=round(distance_km, 2),
        minimum_order_paise=minimum_order_paise,
        shortfall_paise=shortfall,
        meets_minimum=shortfall == 0,
    )
