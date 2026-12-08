"""Calculate operational metrics from fixture records and completed runs."""
from . import engine


def dashboard_metrics(recent, pending: int) -> dict:
    observed = engine.dashboard_metrics()
    recent_evaluation = next(
        (
            run.result["optimization"] for run in recent
            if run.result.get("optimization") and run.result["optimization"].get("savings") is not None
        ),
        {},
    )

    def percent(value):
        return value * 100 if value is not None else None

    rows = [
        ("spend", "Total procurement spend", observed["procurement_spend"], "USD", "Synthetic purchase order ledger"),
        ("savings", "Potential cost reduction", recent_evaluation.get("savings"), "USD", "Projected savings from the latest comparable run"),
        ("stockouts", "Critical stockout risks", observed["critical_stockout_risks"], "count", "Stock covering less than seven days of trailing demand"),
        ("approvals", "Pending procurement approvals", pending, "count", "Active reviews in this demo session"),
        ("reliability", "Supplier reliability", percent(observed["supplier_reliability"]), "%", "Mean supplier delivery performance"),
        ("carrying", "Inventory carrying cost", observed["inventory_carrying_cost"], "USD", "Annual carrying rate applied to synthetic inventory value"),
        ("excess", "Excess inventory value", observed["excess_inventory_value"], "USD", "Units above target multiplied by inventory valuation"),
        ("open_orders", "Open purchase orders", observed["open_purchase_orders"], "count", "Open and delayed synthetic orders"),
        ("delivery", "On-time delivery rate", percent(observed["on_time_delivery_rate"]), "%", "Delivered orders on or before their expected date"),
        ("emergency", "Emergency purchase exposure", observed["emergency_purchase_exposure"], "USD", "Synthetic emergency order spend"),
    ]
    return {
        "metrics": [
            {"id": key, "label": label, "value": round(val, 2) if val is not None else None,
             "unit": unit, "description": description}
            for key, label, val, unit, description in rows
        ],
        "activity": [
            {
                "id": run.id,
                "status": run.status,
                "scenario": run.result["scenario"]["title"],
                "scenario_id": run.result["scenario"]["id"],
                "created_at": run.created_at,
            }
            for run in recent
        ],
        "counts": {
            name: len(engine.DATA[name])
            for name in ("inventory", "suppliers", "purchase_orders", "warehouses", "facilities")
        },
    }
