"""Deterministic forecasting, inventory, sourcing, and risk services."""

from collections import defaultdict
from datetime import date, timedelta
from math import ceil, sqrt

import numpy as np
import pandas as pd

from .fixtures import AS_OF, PRIMARY_SKU, make_fixtures
from .settings import approval_threshold
from .solver import optimize  # noqa: F401

DATA = make_fixtures()
WEIGHTS = {"cost": 30, "delivery": 18, "reliability": 23, "quality": 10, "capacity": 8, "terms": 5, "concentration": 6}
CASES = {
    "supplier-disruption": ("Supplier Disruption", "A delayed bearing shipment and rising demand threaten Cleveland assembly.", {}),
    "demand-surge": ("Unexpected Demand Surge", "Test a 65% increase in bearing demand against current sourcing limits.", {"demand_increase": 65}),
    "budget-reduction": ("Procurement Budget Reduction", "Assess mandatory constraints after the buying budget falls to $2,500.", {"budget": 2500}),
    "critical-stockout": ("Critical Material Shortage", "Four bearing units remain while production demand continues.", {"on_hand": 4}),
    "excess-inventory": ("Excess Inventory", "Reserve inventory exceeds 90 days of forecast demand.", {"on_hand": 2200}),
    "supplier-concentration": ("Supplier Concentration", "The historically dominant source accounts for 82% of demand.", {"deadline": 21}),
    "price-increase": ("Supplier Price Increase", "The incumbent increases its quoted unit price by 40%.", {"price_increase": 40}),
    "landed-cost": ("Alternative Landed Cost", "Compare alternatives with different product and freight rates.", {"demand_increase": 30}),
    "unreliable-supplier": ("Low Price, Unreliable Delivery", "The lowest-priced approved bidder falls below the service and quality floors.", {}),
    "minimum-order-conflict": ("Minimum Order Conflict", "Capacity is capped below the minimum order quantity of the qualified regular suppliers.", {"capacity": 25}),
    "production-shortage": ("Production Material Shortage", "A work order calls for more material than Cleveland can allocate.", {"production_quantity": 400, "budget": 14000}),
    "healthy": ("Healthy Procurement", "A 31-day stock position covers forecast usage and the production allocation.", {"on_hand": 540, "demand_increase": 0, "lead_time": 3, "price_increase": 0}),
}
SCENARIOS = {
    key: {"id": key, "title": value[0], "description": value[1]} for key, value in CASES.items()
}

DEMAND_BY_SKU: dict[str, list[dict]] = defaultdict(list)
for item in DATA["demand_history"]:
    DEMAND_BY_SKU[item["sku"]].append({"date": item["date"], "quantity": item["quantity"]})
ITEM_BY_SKU = {item["sku"]: item for item in DATA["inventory"]}
SUPPLIER_BY_ID = {item["id"]: item for item in DATA["suppliers"]}
USAGE = sorted(
    DATA["inventory"],
    key=lambda item: item["annual_usage_units"] * item["unit_cost"],
    reverse=True,
)
TOTAL_USAGE = sum(item["annual_usage_units"] * item["unit_cost"] for item in USAGE)
ABC = {}
cumulative = 0.0
for item in USAGE:
    ABC[item["sku"]] = "A" if cumulative < 0.8 else "B" if cumulative < 0.95 else "C"
    cumulative += item["annual_usage_units"] * item["unit_cost"] / TOTAL_USAGE


def scenario(identifier: str, overrides: dict | None = None) -> dict:
    """Load a predefined scenario and apply non-null, supported overrides."""
    metadata = SCENARIOS[identifier]
    item = ITEM_BY_SKU[PRIMARY_SKU]
    config = {
        **metadata, "sku": item["sku"], "item_name": item["name"], "warehouse": item["warehouse"],
        "facility": item["facility"], "as_of": AS_OF.isoformat(), "on_hand": item["on_hand"],
        "unit_cost": item["unit_cost"], "demand_history": DEMAND_BY_SKU[PRIMARY_SKU],
        "demand_increase": 32, "lead_time": 18, "price_increase": 12, "budget": 7200,
        "deadline": 7, "safety_stock": 35, "capacity": 350, "emergency": False,
        "production_quantity": 150, "production_due_days": 7, "planning_horizon": 20,
        "weights": WEIGHTS.copy(), **DATA["policies"], "approval_threshold": approval_threshold(),
    }
    config.update(CASES[identifier][2])
    supplied = {key: value for key, value in (overrides or {}).items() if value is not None}
    aliases = {
        "demand_increase_pct": "demand_increase", "supplier_lead_time": "lead_time", "supplier_lead_time_days": "lead_time",
        "price_increase_pct": "price_increase", "supplier_price_increase": "price_increase",
        "supplier_price_increase_pct": "price_increase", "deadline_days": "deadline", "delivery_deadline": "deadline",
        "minimum_safety_stock": "safety_stock", "supplier_capacity": "capacity",
        "emergency_available": "emergency", "emergency_purchasing": "emergency",
    }
    allowed = {
        "demand_increase", "lead_time", "price_increase", "budget", "deadline", "safety_stock",
        "capacity", "emergency", "weights",
    }
    for key, value in supplied.items():
        normalized = aliases.get(key, key)
        if normalized not in allowed:
            raise ValueError(f"Unsupported scenario override: {key}")
        if normalized == "weights":
            unknown = set(value).difference(WEIGHTS)
            if unknown:
                raise ValueError("Unknown supplier scoring weights.")
            config["weights"].update(value)
        else:
            config[normalized] = value
    if not all(np.isfinite(value) and 0 <= value <= 100 for value in config["weights"].values()):
        raise ValueError("Supplier scoring weights must range from 0 to 100.")
    if sum(config["weights"].values()) <= 0:
        raise ValueError("At least one positive supplier scoring weight is required.")
    return config


def _predict(history: np.ndarray, method: str, horizon: int) -> np.ndarray:
    if method == "Seasonal naive":
        return np.resize(history[-7:], horizon)
    if method == "Exponential smoothing":
        level = history[0]
        for quantity in history[1:]:
            level = 0.22 * quantity + 0.78 * level
        return np.full(horizon, level)
    return np.full(horizon, history[-28:].mean())


def forecast(s: dict) -> dict:
    """Select the least absolute-error method using a rolling seven-day backtest."""
    history = s["demand_history"]
    samples = np.array([row["quantity"] for row in history], dtype=float)
    if not len(samples):
        raise ValueError("At least one demand observation is required.")
    methods = ["Moving average", "Exponential smoothing"]
    if len(samples) >= 28:
        methods.append("Seasonal naive")
    origins = list(range(max(14, len(samples) - 56), len(samples) - 6, 7))
    method_scores = {}
    for method in methods:
        errors, actual = [], []
        for origin in origins:
            observed = samples[origin:origin + 7]
            errors.extend(abs(observed - _predict(samples[:origin], method, 7)))
            actual.extend(observed)
        if errors:
            total_actual = float(sum(actual))
            method_scores[method] = {
                "mae": round(float(np.mean(errors)), 4),
                "wape": round(float(sum(errors)) / total_actual, 4) if total_actual else None,
            }
    selected = min(method_scores, key=lambda method: method_scores[method]["mae"]) if method_scores else methods[0]
    horizon = max(90, int(s["deadline"]), int(s["planning_horizon"]))
    projection = _predict(samples, selected, horizon) * (1 + s["demand_increase"] / 100)
    previous = samples[-56:-28].mean() if len(samples) >= 56 else 0
    recent = samples[-28:].mean()
    return {
        "method": selected, "history": history,
        "forecasts": [{"days": days, "quantity": ceil(float(projection[:days].sum()))} for days in (7, 30, 90)],
        "daily_demand": round(float(projection[:7].mean()), 4),
        "daily_projection": [round(float(value), 4) for value in projection],
        "mae": method_scores.get(selected, {}).get("mae"),
        "wape": method_scores.get(selected, {}).get("wape"), "backtest_count": len(origins) * 7,
        "backtest": method_scores, "trend": round(float(recent / previous - 1), 4) if previous else None,
        "observations": len(history),
        "assumptions": [
            "Forecast candidates use historical daily usage through the day before analysis.",
            "Backtest metrics use rolling seven-day windows and exclude the scenario uplift.",
            "The configured demand uplift scales projected daily demand uniformly.",
            "Point estimates are shown without probabilistic confidence intervals.",
        ],
    }


def inventory(s: dict, f: dict) -> dict:
    """Measure stock position against point forecasts and production commitments."""
    on_hand = s["on_hand"]
    daily = f["daily_demand"]
    noise = float(np.std([entry["quantity"] for entry in f["history"][-56:]], ddof=1)) if len(f["history"]) > 1 else 0.0
    lead_time = s["lead_time"]
    service_buffer = ceil(1.645 * noise * sqrt(lead_time))
    safety_stock = max(s["safety_stock"], service_buffer)
    reorder_point = ceil(daily * lead_time + safety_stock)
    excess_units = max(0, on_hand - f["forecasts"][-1]["quantity"] - safety_stock)
    demand = np.cumsum(f["daily_projection"])
    work_due = max(1, min(len(demand), s["production_due_days"]))
    committed_demand = demand.copy()
    committed_demand[work_due - 1:] = np.maximum(committed_demand[work_due - 1:], s["production_quantity"])
    stockout_indexes = np.flatnonzero(committed_demand > on_hand)
    offset = int(stockout_indexes[0]) if len(stockout_indexes) else None
    stockout_date = (date.fromisoformat(s["as_of"]) + timedelta(days=offset + 1)).isoformat() if offset is not None else None
    horizon = max(s["deadline"], min(len(demand), s["planning_horizon"]))
    required = max(0, ceil(float(committed_demand[horizon - 1])) + safety_stock - on_hand)
    production_gap = max(0, s["production_quantity"] - on_hand)
    return {
        "sku": s["sku"], "warehouse": s["warehouse"], "facility": s["facility"], "on_hand": on_hand,
        "days_remaining": round(on_hand / daily, 1) if daily else None, "reorder_point": reorder_point,
        "safety_stock": safety_stock, "stockout_date": stockout_date, "days_to_stockout": offset + 1 if offset is not None else None,
        "excess_units": excess_units, "excess_value": round(excess_units * s["unit_cost"], 2),
        "carrying_cost": round(on_hand * s["unit_cost"] * s["carrying_rate"], 2),
        "abc_class": ABC.get(s["sku"], "C"), "production_shortage": production_gap,
        "required_quantity": required, "production_requirements": [{
            **next(row for row in DATA["production_requirements"] if row["sku"] == s["sku"]),
            "quantity": s["production_quantity"], "shortage": production_gap,
        }],
        "assumptions": [
            "Safety stock is the greater of the configured floor and a 1.645 × historical daily standard deviation × square-root-of-lead-time heuristic.",
            "Committed production and demand forecasts overlap. The projection uses their maximum rather than adding them.",
            "Undelivered receipts do not reduce computed procurement exposure.",
            "ABC tiers use cumulative estimated inventory usage value at 80% and 95% cutoffs.",
        ],
    }


def suppliers(s: dict) -> list[dict]:
    """Rank catalog offers using normalized, published procurement criteria."""
    offers = []
    raw = [row for row in DATA["supplier_products"] if row["sku"] == s["sku"]]
    for item in raw:
        master = SUPPLIER_BY_ID[item["supplier_id"]]
        offer = {**item, **master}
        if master["id"] == "SUP-01":
            offer["unit_price"] = round(item["unit_price"] * (1 + s["price_increase"] / 100), 2)
            offer["lead_time"] = s["lead_time"]
        offer["capacity"] = min(item["capacity"], s["capacity"])
        offer["emergency_premium"] = 4.50 if item["emergency"] else 0
        offer["landed_unit_cost"] = round(offer["unit_price"] + item["transport_cost"] + offer["emergency_premium"], 2)
        failures = [
            detail
            for failed, detail in (
                (not offer["approved"], "Supplier is not approved."),
                (offer["lead_time"] > s["deadline"], "Lead time exceeds the required deadline."),
                (offer["on_time"] < s["min_on_time"], "On-time performance is below the policy floor."),
                (offer["quality"] < s["min_quality"], "Quality performance is below the policy floor."),
                (offer["capacity"] < offer["moq"], "Capacity is below the minimum order quantity."),
                (offer["emergency"] and not s["emergency"], "Emergency purchasing is disabled."),
            )
            if failed
        ]
        offer.update(eligible=not failures, eligibility_reasons=failures)
        offers.append(offer)
    cheapest = min(offer["landed_unit_cost"] for offer in offers)
    fastest = min(offer["lead_time"] for offer in offers)
    capacity_max = max(offer["capacity"] for offer in offers) or 1
    total_weight = sum(s["weights"].values())
    for offer in offers:
        ratios = {
            "cost": cheapest / offer["landed_unit_cost"], "delivery": fastest / offer["lead_time"],
            "reliability": offer["on_time"], "quality": offer["quality"], "capacity": offer["capacity"] / capacity_max,
            "terms": min(1.0, offer["payment_terms"] / 60), "concentration": 1 - offer["concentration"],
        }
        breakdown = {name: round(100 * score * s["weights"][name] / total_weight, 2) for name, score in ratios.items()}
        offer.update(score=round(sum(breakdown.values()), 2), breakdown=breakdown)
    return sorted(offers, key=lambda offer: (-offer["score"], offer["id"]))


def risks(s: dict, f: dict, i: dict, offers: list[dict]) -> list[dict]:
    """Report synthetic observations and projected exposures separately."""
    result: list[dict] = []

    def add(category, severity, evidence, exposure, mitigation, kind="Projected"):
        result.append({
            "id": f"{s['id']}:{category}", "category": category, "severity": severity, "sku": s["sku"],
            "facility": s["facility"], "evidence": evidence, "exposure": exposure, "mitigation": mitigation,
            "kind": kind, "assumptions": "Based on the synthetic scenario as of " + s["as_of"] + ".",
        })

    days = i["days_to_stockout"]
    deadline = min(s["deadline"], days or s["deadline"])
    eligible = [offer for offer in offers if offer["eligible"] and offer["lead_time"] <= deadline]
    supplier = next(offer for offer in offers if offer["id"] == "SUP-01")
    if days is not None and days <= 30:
        add("stockout", "critical" if days <= 7 else "high", f"Stock is projected to run below demand on {i['stockout_date']}.",
            i["required_quantity"], "Source qualified material before the projected stockout.")
    if s["lead_time"] > 3:
        event_kind = "Observed" if s["lead_time"] == 18 else "Projected"
        add("supplier_delay", "high", f"PO-10241 originally had a three-day delivery window. The scenario uses {s['lead_time']} days.",
            250, "Review alternatives that can meet the delivery deadline.", event_kind)
    if i["required_quantity"] and supplier["concentration"] > s["concentration_limit"]:
        add("supplier_concentration", "high", "The incumbent represents 82% of historical sourcing for this material.",
            supplier["concentration"], "Split replenishment across approved, qualified suppliers.", "Observed")
    capacity_gap = i["required_quantity"] - sum(row["capacity"] for row in eligible)
    if capacity_gap > 0:
        add("capacity_limit", "high", f"Qualified capacity available by day {deadline} is below the calculated requirement.",
            capacity_gap, "Review production timing or identify additional qualified supply.")
    if s["price_increase"] >= 10:
        add("price_increase", "medium", f"The incumbent's configured quote is {s['price_increase']}% higher.",
            round(supplier["unit_price"] - 20.75, 2), "Compare freight-inclusive alternatives.",
            "Observed" if s["price_increase"] == 12 else "Projected")
    if s["demand_increase"] >= 25 or (f["trend"] is not None and abs(f["trend"]) >= 0.2):
        add("demand_volatility", "medium", f"Forecast applies a {s['demand_increase']}% demand uplift.",
            f["forecasts"][1]["quantity"], "Reforecast after the next production schedule release.")
    if len(eligible) == 1 and i["required_quantity"]:
        add("single_source", "high", "Only one qualified offer satisfies the current sourcing gates.",
            1, "Qualify another source before attempting to meet the concentration policy.")
    if i["production_shortage"] > 0:
        add("production_interruption", "critical", "On-hand inventory cannot cover the committed work order.",
            i["production_shortage"], "Allocate stock to the affected work order and expedite a qualified replenishment.")
    if eligible:
        cost_floor = i["required_quantity"] * min(row["landed_unit_cost"] for row in eligible)
        if cost_floor > s["budget"]:
            add("budget", "high", f"Even the landed-cost lower bound of ${cost_floor:,.2f} exceeds the budget.",
                round(cost_floor - s["budget"], 2), "Reassess demand timing or request a new authorized budget.")
    unreliable = [row for row in offers if row["approved"] and row["on_time"] < s["min_on_time"]]
    if i["required_quantity"] and unreliable:
        vendor = min(unreliable, key=lambda row: row["landed_unit_cost"])
        add("supplier_reliability", "high",
            f"{vendor['name']} reported {vendor['on_time']:.0%} on-time delivery, below the {s['min_on_time']:.0%} policy floor.",
            vendor["on_time"], "Limit procurement to suppliers meeting the delivery and quality policies.", "Observed")
    if i["required_quantity"] and any(not row["approved"] for row in offers):
        add("unapproved_supplier", "medium", "One catalog quote is from an unapproved supplier and is excluded from optimization.",
            sum(not row["approved"] for row in offers), "Use an approved source or complete supplier onboarding.", "Observed")
    if i["excess_units"]:
        add("excess_inventory", "medium", f"Inventory exceeds 90-day projected demand plus safety stock by {i['excess_units']} units.",
            i["excess_value"], "Defer buying and review available stock for interfacility transfers.")
    return result


def inventory_directory() -> list[dict]:
    """Calculate portfolio-level inventory estimates using trailing demand."""
    rows = []
    for item in DATA["inventory"]:
        sku = item["sku"]
        daily = sum(day["quantity"] for day in DEMAND_BY_SKU[sku][-28:]) / 28
        days = item["on_hand"] / daily if daily else None
        excess = max(0, item["on_hand"] - ceil(daily * 90))
        rows.append({
            **item, "abc_class": ABC[sku], "daily_demand": round(daily, 2),
            "days_remaining": round(days, 1) if days is not None else None,
            "critical": days is not None and days < 7,
            "excess_units": excess, "excess_value": round(excess * item["unit_cost"], 2),
            "carrying_cost": round(item["on_hand"] * item["unit_cost"] * DATA["policies"]["carrying_rate"], 2),
            "inventory_value": round(item["on_hand"] * item["unit_cost"], 2),
        })
    return rows


def dashboard_metrics() -> dict:
    """Derive aggregates directly from the synthetic operational records."""
    records = inventory_directory()
    orders = pd.DataFrame(DATA["purchase_orders"])
    orders["order_value"] = orders["quantity"] * orders["unit_cost"]
    received = orders.loc[orders["received_at"].notna()]
    return {
        "inventory_value": round(sum(row["inventory_value"] for row in records), 2),
        "procurement_spend": round(float(received["order_value"].sum()), 2),
        "inventory_carrying_cost": round(sum(row["carrying_cost"] for row in records), 2),
        "critical_stockout_risks": sum(row["critical"] for row in records),
        "excess_inventory_value": round(sum(row["excess_value"] for row in records), 2),
        "supplier_reliability": round(float(np.mean([row["on_time"] for row in DATA["suppliers"]])), 4),
        "open_purchase_orders": len(orders) - len(received),
        "on_time_delivery_rate": round(float(received["on_time"].mean()), 4),
        "emergency_purchase_exposure": round(float(received.loc[received["emergency"], "order_value"].sum()), 2),
    }
