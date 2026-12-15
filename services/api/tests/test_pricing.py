"""The pricing engine, unit by unit. If this drifts, quotes and orders disagree."""

from __future__ import annotations

from app.core.pricing import compute_breakdown, delivery_fee


def test_delivery_fee_covers_the_first_kilometres_with_the_base() -> None:
    assert delivery_fee(base_paise=2500, per_km_paise=700, distance_km=0.0) == 2500
    assert delivery_fee(base_paise=2500, per_km_paise=700, distance_km=2.9) == 2500


def test_delivery_fee_adds_per_kilometre_beyond_the_base_distance() -> None:
    # 5 km is 2 km beyond the included 3 km.
    assert delivery_fee(base_paise=2500, per_km_paise=700, distance_km=5.0) == 3900


def test_delivery_fee_is_capped() -> None:
    assert delivery_fee(base_paise=2500, per_km_paise=700, distance_km=40.0) == 6000


def test_delivery_fee_rounds_to_a_rupee() -> None:
    fee = delivery_fee(base_paise=2500, per_km_paise=650, distance_km=3.7)
    assert fee % 100 == 0


def test_breakdown_matches_a_hand_computed_bill() -> None:
    breakdown = compute_breakdown(
        item_total_paise=32000,
        packaging_paise=1500,
        delivery_fee_paise=2500,
        platform_fee_paise=500,
        distance_km=1.2,
        minimum_order_paise=19900,
        gst_food_pct=5.0,
        gst_fee_pct=18.0,
    )
    # Food and packaging at 5%: (32000 + 1500) * 0.05 = 1675
    # Delivery and platform at 18%: (2500 + 500) * 0.18 = 540
    assert breakdown.food_tax_paise == 1675
    assert breakdown.fee_tax_paise == 540
    assert breakdown.tax_paise == 2215
    assert breakdown.total_paise == 32000 + 1500 + 2500 + 500 + 2215
    assert breakdown.meets_minimum is True
    assert breakdown.shortfall_paise == 0


def test_minimum_order_reports_the_shortfall() -> None:
    breakdown = compute_breakdown(
        item_total_paise=12000,
        packaging_paise=0,
        delivery_fee_paise=2500,
        platform_fee_paise=500,
        distance_km=1.0,
        minimum_order_paise=19900,
        gst_food_pct=5.0,
        gst_fee_pct=18.0,
    )
    assert breakdown.meets_minimum is False
    assert breakdown.shortfall_paise == 7900


def test_zero_priced_food_never_produces_a_negative_bill() -> None:
    breakdown = compute_breakdown(
        item_total_paise=0,
        packaging_paise=0,
        delivery_fee_paise=2500,
        platform_fee_paise=500,
        distance_km=1.0,
        minimum_order_paise=0,
        gst_food_pct=5.0,
        gst_fee_pct=18.0,
    )
    assert breakdown.total_paise == 2500 + 500 + 540
