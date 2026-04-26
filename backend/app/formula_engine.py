from collections import defaultdict
from statistics import mean
from .db import get_conn

DEFAULT_THEORETICAL_CAPACITY_KG = 120000.0
DEFAULT_ULD_CAPACITY_KG = 3200.0
BASE_PRICE = 30.2
BASE_CAPACITY = 38.0


def _fetch_facts():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM normalized_fact").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def recalc_indexes():
    facts = _fetch_facts()
    awbs = [f for f in facts if f["fact_type"] == "awb"]
    ulds = [f for f in facts if f["fact_type"] == "uld_loading"]
    rates = [f for f in facts if f["fact_type"] == "rate_policy"]

    total_weight = sum(f["weight_kg"] or 0 for f in awbs) or sum(f["weight_kg"] or 0 for f in ulds)
    uld_count = len({f["uld_id"] for f in ulds if f.get("uld_id")}) or len({f["uld_id"] for f in awbs if f.get("uld_id")})

    # Price Index: use latest policy price if present, otherwise synthetic from MC/K structure.
    latest_price = max([r["price_100kg"] for r in rates if r.get("price_100kg")], default=None)
    if latest_price is None and awbs:
        density_avg = mean([(f["chargeable_weight"] or 0) / f["weight_kg"] for f in awbs if f.get("weight_kg")])
        latest_price = BASE_PRICE * density_avg
    price_index = round((latest_price or BASE_PRICE) / BASE_PRICE * 100, 2)

    capacity_index = round((uld_count / BASE_CAPACITY) * 100, 2) if BASE_CAPACITY else 100.0
    load_factor_index = round(total_weight / DEFAULT_THEORETICAL_CAPACITY_KG * 100, 2)

    # Cargo Structure Index: 高价值/敏感/电商相关货类占比加权
    high_value_keywords = ["ELI", "ELM", "CHEMICAL", "T-SHIRT", "DISPLAY", "BOTTLE"]
    hv_weight = 0.0
    for f in awbs:
        cargo = f.get("cargo_type") or ""
        if any(k in cargo for k in high_value_keywords):
            hv_weight += f.get("weight_kg") or 0
    cargo_structure_index = round((hv_weight / total_weight * 100), 2) if total_weight else 0

    density_values = [(f["chargeable_weight"] or 0) / f["weight_kg"] for f in awbs if f.get("weight_kg")]
    density_index = round(mean(density_values) * 100, 2) if density_values else 100.0

    avg_uld_weight = mean([f["weight_kg"] for f in ulds if f.get("weight_kg")]) if ulds else 0
    uld_efficiency_index = round(avg_uld_weight / DEFAULT_ULD_CAPACITY_KG * 100, 2) if avg_uld_weight else 0

    composite = round(price_index * 0.35 + load_factor_index * 0.30 + capacity_index * 0.20 + cargo_structure_index * 0.15, 2)

    results = [
        ("PI", "运价指数", "global", None, price_index, "点", "基于最新公布价或成交结构推算，基期=100"),
        ("CI", "容量指数", "global", None, capacity_index, "点", "按ULD投放数量相对基期计算"),
        ("LFI", "载运率指数", "global", None, load_factor_index, "%", "实际货量/理论最大载量"),
        ("CSI", "货物结构指数", "global", None, cargo_structure_index, "点", "高价值/敏感/电商相关货物占比"),
        ("DI", "密度指数", "global", None, density_index, "点", "平均计费重量/实际重量，乘以100"),
        ("ULDI", "ULD利用效率指数", "global", None, uld_efficiency_index, "%", "平均ULD装载重量/理论ULD容量"),
        ("CEI", "综合景气指数", "global", None, composite, "点", "价格、载运、容量、结构加权"),
    ]

    # Route summaries
    by_route = defaultdict(list)
    for f in awbs:
        if f.get("route"):
            by_route[f["route"]].append(f)
    for route, rows in by_route.items():
        w = sum(r.get("weight_kg") or 0 for r in rows)
        route_share = round(w / total_weight * 100, 2) if total_weight else 0
        results.append(("RWI", "航线货量占比指数", "route", route, route_share, "%", f"{route}货量占总体比例"))

    conn = get_conn()
    conn.execute("DELETE FROM index_result")
    conn.executemany(
        "INSERT INTO index_result(code,name,scope,route,value,unit,explanation) VALUES(?,?,?,?,?,?,?)",
        results,
    )
    conn.commit()
    conn.close()
    return results
