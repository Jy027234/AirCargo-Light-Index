"""Formula engine — calculate 7 cargo indexes from normalized facts.

Optimizations:
- Use SQL aggregation instead of loading all rows into memory
- Single query for most statistics
- Efficient route aggregation with GROUP BY
"""
from collections import defaultdict
from statistics import mean
from typing import Any

from sqlalchemy import func, case
from sqlalchemy.orm import Session

from ..models import FormulaConfig, IndexResult, NormalizedFact

DEFAULT_THEORETICAL_CAPACITY_KG = 120000.0
DEFAULT_ULD_CAPACITY_KG = 3200.0
BASE_PRICE = 30.2
BASE_CAPACITY = 38.0

HIGH_VALUE_KEYWORDS = ["ELI", "ELM", "CHEMICAL", "T-SHIRT", "DISPLAY", "BOTTLE"]


def _safe_div(numerator: float, denominator: float, default: float = 0.0) -> float:
    return numerator / denominator if denominator else default


def recalc_indexes(db: Session) -> list[dict[str, Any]]:
    """Recalculate all indexes using SQL aggregation for efficiency."""

    # --- Single-query aggregate stats for awb facts ---
    awb_stats = db.query(
        func.sum(NormalizedFact.weight_kg).label("total_weight"),
        func.count(NormalizedFact.id).label("awb_count"),
        func.avg(_safe_div_sql(NormalizedFact.chargeable_weight, NormalizedFact.weight_kg, 1.0)).label("avg_density"),
    ).filter(NormalizedFact.fact_type == "awb").first()

    total_weight = awb_stats.total_weight or 0.0
    avg_density = awb_stats.avg_density or 1.0

    # --- ULD count from uld_loading facts, fallback to distinct uld_id from awb ---
    uld_count = db.query(func.count(func.distinct(NormalizedFact.uld_id)))\
        .filter(NormalizedFact.fact_type == "uld_loading").scalar() or 0

    if uld_count == 0:
        uld_count = db.query(func.count(func.distinct(NormalizedFact.uld_id)))\
            .filter(NormalizedFact.fact_type == "awb").scalar() or 0

    # --- Average ULD weight ---
    avg_uld_weight = db.query(func.avg(NormalizedFact.weight_kg))\
        .filter(NormalizedFact.fact_type == "uld_loading")\
        .filter(NormalizedFact.weight_kg.isnot(None)).scalar() or 0.0

    # --- Latest price from rate_policy ---
    latest_price = db.query(NormalizedFact.price_100kg)\
        .filter(NormalizedFact.fact_type == "rate_policy")\
        .filter(NormalizedFact.price_100kg.isnot(None))\
        .order_by(NormalizedFact.created_at.desc()).first()
    latest_price = latest_price[0] if latest_price else None

    # --- High-value cargo weight using SQL CASE ---
    hv_case = case(
        *[(NormalizedFact.cargo_type.contains(kw), NormalizedFact.weight_kg) for kw in HIGH_VALUE_KEYWORDS],
        else_=0.0
    )
    hv_weight = db.query(func.sum(hv_case))\
        .filter(NormalizedFact.fact_type == "awb").scalar() or 0.0

    # --- Calculate indexes ---
    if latest_price is None and total_weight > 0:
        latest_price = BASE_PRICE * avg_density

    price_index = round(_safe_div(latest_price or BASE_PRICE, BASE_PRICE, 1.0) * 100, 2)
    capacity_index = round(_safe_div(uld_count, BASE_CAPACITY, 0.0) * 100, 2)
    load_factor_index = round(_safe_div(total_weight, DEFAULT_THEORETICAL_CAPACITY_KG, 0.0) * 100, 2)
    cargo_structure_index = round(_safe_div(hv_weight, total_weight, 0.0) * 100, 2)
    density_index = round(avg_density * 100, 2) if avg_density else 100.0
    uld_efficiency_index = round(_safe_div(avg_uld_weight, DEFAULT_ULD_CAPACITY_KG, 0.0) * 100, 2)

    composite = round(
        price_index * 0.35
        + load_factor_index * 0.30
        + capacity_index * 0.20
        + cargo_structure_index * 0.15,
        2,
    )

    results = [
        ("PI", "运价指数", "global", None, price_index, "点", "基于最新公布价或成交结构推算，基期=100"),
        ("CI", "容量指数", "global", None, capacity_index, "点", "按ULD投放数量相对基期计算"),
        ("LFI", "载运率指数", "global", None, load_factor_index, "%", "实际货量/理论最大载量"),
        ("CSI", "货物结构指数", "global", None, cargo_structure_index, "点", "高价值/敏感/电商相关货物占比"),
        ("DI", "密度指数", "global", None, density_index, "点", "平均计费重量/实际重量，乘以100"),
        ("ULDI", "ULD利用效率指数", "global", None, uld_efficiency_index, "%", "平均ULD装载重量/理论ULD容量"),
        ("CEI", "综合景气指数", "global", None, composite, "点", "价格、载运、容量、结构加权"),
    ]

    # --- Route aggregation via SQL GROUP BY ---
    route_rows = db.query(
        NormalizedFact.route,
        func.sum(NormalizedFact.weight_kg).label("route_weight")
    ).filter(NormalizedFact.fact_type == "awb")\
     .filter(NormalizedFact.route.isnot(None))\
     .group_by(NormalizedFact.route).all()

    for route, route_weight in route_rows:
        route_share = round(_safe_div(route_weight or 0, total_weight, 0.0) * 100, 2)
        results.append(("RWI", "航线货量占比指数", "route", route, route_share, "%", f"{route}货量占总体比例"))

    # --- Persist to DB ---
    db.query(IndexResult).filter(IndexResult.scope.in_(["global", "route"])).delete(synchronize_session=False)
    db.commit()

    db_results = []
    for code, name, scope, route, value, unit, explanation in results:
        r = IndexResult(
            code=code,
            name=name,
            scope=scope,
            route=route,
            value=value,
            unit=unit,
            explanation=explanation,
        )
        db.add(r)
        db_results.append({
            "code": code,
            "name": name,
            "scope": scope,
            "route": route,
            "value": value,
            "unit": unit,
            "explanation": explanation,
        })
    db.commit()
    return db_results


def _safe_div_sql(numerator, denominator, default):
    """SQL-safe division expression for SQLAlchemy."""
    return case((denominator != 0, numerator / denominator), else_=default)
