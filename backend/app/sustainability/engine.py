from typing import Any

from sqlalchemy.orm import Session

from app.models import EnvironmentalMetric, SmartBin, SustainabilityReport, WasteCategory


def build_sustainability_overview(db: Session) -> dict[str, Any]:
    metrics = db.query(EnvironmentalMetric).order_by(EnvironmentalMetric.period_month).all()
    categories = {c.slug: c for c in db.query(WasteCategory).all()}

    monthly_map: dict[str, dict[str, float]] = {}
    category_map: dict[str, dict[str, float]] = {}

    total_measured = 0.0
    total_diverted = 0.0
    total_landfill = 0.0
    total_co2e_est = 0.0
    organic_composted = 0.0
    recycled_dry = 0.0
    ewaste_collected = 0.0

    for m in metrics:
        total_measured += m.measured_kg
        total_diverted += m.diverted_kg
        total_landfill += m.landfill_kg
        total_co2e_est += m.estimated_co2e_avoided_kg

        if m.category == "organic":
            organic_composted += m.diverted_kg
        elif m.category == "e-waste":
            ewaste_collected += m.diverted_kg
        elif m.category in {"plastic", "paper", "cardboard", "metal", "glass"}:
            recycled_dry += m.diverted_kg

        mm = monthly_map.setdefault(m.period_month, {"month": m.period_month, "measured_kg": 0.0, "diverted_kg": 0.0, "landfill_kg": 0.0, "estimated_co2e_kg": 0.0})
        mm["measured_kg"] = round(mm["measured_kg"] + m.measured_kg, 1)
        mm["diverted_kg"] = round(mm["diverted_kg"] + m.diverted_kg, 1)
        mm["landfill_kg"] = round(mm["landfill_kg"] + m.landfill_kg, 1)
        mm["estimated_co2e_kg"] = round(mm["estimated_co2e_kg"] + m.estimated_co2e_avoided_kg, 1)

        cm = category_map.setdefault(m.category, {"category": m.category, "measured_kg": 0.0, "diverted_kg": 0.0, "landfill_kg": 0.0, "estimated_co2e_kg": 0.0})
        cm["measured_kg"] = round(cm["measured_kg"] + m.measured_kg, 1)
        cm["diverted_kg"] = round(cm["diverted_kg"] + m.diverted_kg, 1)
        cm["landfill_kg"] = round(cm["landfill_kg"] + m.landfill_kg, 1)
        cm["estimated_co2e_kg"] = round(cm["estimated_co2e_kg"] + m.estimated_co2e_avoided_kg, 1)

    recycling_rate = round((recycled_dry / total_measured * 100.0) if total_measured else 0.0, 1)
    diversion_rate = round((total_diverted / total_measured * 100.0) if total_measured else 0.0, 1)

    # Data-driven recommendations
    high_fill_bins = db.query(SmartBin).filter(SmartBin.fill_level_pct >= 85.0).all()
    recommendations = []
    if high_fill_bins:
        market_count = sum(1 for b in high_fill_bins if b.location_type == "market")
        recommendations.append(
            f"{len(high_fill_bins)} smart bins are above 85% fill ({market_count} in market zones). Prioritizing these stops reduces overflow dumping."
        )
    if category_map.get("plastic", {}).get("landfill_kg", 0) > 500:
        recommendations.append(
            "Plastic residual leakage remains notable. Target rinse-and-segregate outreach at high-volume residential and transit wards."
        )
    if organic_composted > 0:
        recommendations.append(
            "Organic waste represents the largest diversion opportunity; decentralized ward composting cuts wet-waste transport tonnage."
        )

    factors = [
        {
            "category": slug,
            "co2e_factor_kg_per_kg": cat.co2e_factor_kg_per_kg,
            "source": cat.factor_source,
        }
        for slug, cat in categories.items()
        if slug != "unknown"
    ]

    reports = db.query(SustainabilityReport).order_by(SustainabilityReport.created_at.desc()).all()

    return {
        "data_classification": "DEMONSTRATION_AND_ESTIMATED",
        "disclaimer": (
            "Carbon avoidance figures are CALCULATED ESTIMATES using indicative EPA WARM / CPCB conversion factors, "
            "not direct atmospheric measurements. Quantities reflect seeded demonstration data."
        ),
        "totals": {
            "total_processed_measured_kg": round(total_measured, 1),
            "dry_recycled_kg": round(recycled_dry, 1),
            "organic_composted_kg": round(organic_composted, 1),
            "ewaste_collected_kg": round(ewaste_collected, 1),
            "landfill_residual_kg": round(total_landfill, 1),
            "diversion_rate_pct": diversion_rate,
            "dry_recycling_rate_pct": recycling_rate,
            "estimated_co2e_avoided_kg": round(total_co2e_est, 1),
        },
        "monthly_trends": list(monthly_map.values()),
        "by_category": list(category_map.values()),
        "conversion_factors": factors,
        "recommendations": recommendations,
        "reports": [
            {
                "id": r.id,
                "title": r.title,
                "period_month": r.period_month,
                "total_processed_kg": r.total_processed_kg,
                "recycling_rate_pct": r.recycling_rate_pct,
                "diversion_rate_pct": r.diversion_rate_pct,
                "estimated_co2e_avoided_kg": r.estimated_co2e_avoided_kg,
                "recommendations": r.recommendations_json,
                "data_label": r.data_label,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in reports
        ],
    }
