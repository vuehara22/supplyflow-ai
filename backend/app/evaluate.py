"""Replay seeded scenarios and independently verify returned purchase plans."""

import json
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from statistics import mean, median
from time import perf_counter

from app import engine
from app.fixtures import SEED
from app.workflow import run_workflow

EXPECTED = {
    "supplier-disruption": (
        "optimal",
        {"stockout", "supplier_delay", "production_interruption"},
    ),
    "demand-surge": ("infeasible", {"demand_volatility", "capacity_limit", "budget"}),
    "budget-reduction": ("infeasible", {"budget"}),
    "critical-stockout": ("infeasible", {"stockout"}),
    "excess-inventory": ("no_purchase_required", {"excess_inventory"}),
    "supplier-concentration": ("optimal", {"supplier_concentration"}),
    "price-increase": ("optimal", {"price_increase"}),
    "landed-cost": ("optimal", set()),
    "unreliable-supplier": ("optimal", {"supplier_reliability"}),
    "minimum-order-conflict": ("infeasible", {"capacity_limit"}),
    "production-shortage": ("optimal", {"production_interruption"}),
    "healthy": ("no_purchase_required", set()),
}


def _money(value: float) -> Decimal:
    return Decimal(str(value))


def _verify(plan: dict, state: dict, config: dict, offers: dict) -> list[str]:
    lines = plan["lines"]
    total_quantity = sum(line["quantity"] for line in lines)
    by_supplier = Counter()
    start = date.fromisoformat(config["as_of"])
    deadline = start + timedelta(days=state["effective_deadline_days"])
    violations = []
    if total_quantity < state["required_quantity"]:
        violations.append("required_quantity")
    total_cost = sum((_money(line["total_cost"]) for line in lines), Decimal(0))
    if total_cost != _money(plan["total_cost"]) or total_cost > _money(
        config["budget"]
    ):
        violations.append("budget_or_totals")
    for line in lines:
        supplier_id = line["supplier_id"]
        offer = offers[supplier_id]
        quantity = line["quantity"]
        by_supplier[supplier_id] += quantity
        delivery = date.fromisoformat(line["delivery_date"])
        if (
            not offer["approved"]
            or not offer["eligible"]
            or offer["on_time"] < config["min_on_time"]
            or offer["quality"] < config["min_quality"]
        ):
            violations.append("supplier_eligibility")
        if (
            not isinstance(quantity, int)
            or not offer["moq"] <= quantity <= offer["capacity"]
        ):
            violations.append("moq_or_quantity")
        if delivery > deadline or delivery != start + timedelta(
            days=offer["lead_time"]
        ):
            violations.append("delivery_deadline")
        if _money(line["total_cost"]) != _money(offer["landed_unit_cost"]) * quantity:
            violations.append("line_cost")
        if line["sku"] != config["sku"] or line["warehouse"] != config["warehouse"]:
            violations.append("destination_or_material")
        if line["emergency"] and not config["emergency"]:
            violations.append("emergency_policy")
    if any(
        quantity > offers[supplier]["capacity"]
        or quantity > total_quantity * _money(config["concentration_limit"])
        for supplier, quantity in by_supplier.items()
    ):
        violations.append("capacity_or_concentration")
    return violations


def _measure(scenario_id: str) -> dict:
    config = engine.scenario(scenario_id)
    start = perf_counter()
    state = run_workflow(config, f"eval-{scenario_id}")
    elapsed_ms = round((perf_counter() - start) * 1000, 3)
    optimization = state["optimization"]
    forecast = state["forecast"]
    offers = {offer["id"]: offer for offer in state["suppliers"]}
    baseline, optimized = optimization.get("baseline"), optimization.get("optimized")
    plan_checks = {
        title: _verify(plan, optimization, config, offers)
        for title, plan in (("baseline", baseline), ("optimized", optimized))
        if plan is not None
    }
    risk_categories = {item["category"] for item in state["risks"]}
    expected_status, expected_risks = EXPECTED[scenario_id]
    expected_workflow = "infeasible" if expected_status == "infeasible" else "completed"
    issues = []
    if (
        state["status"] != expected_workflow
        or optimization.get("status") != expected_status
    ):
        issues.append("unexpected_workflow_or_solver_status")
    if missing := expected_risks - risk_categories:
        issues.append("missing_risks: " + ", ".join(sorted(missing)))
    if any(plan_checks.values()):
        issues.append("constraint_violations")
    if expected_workflow == "infeasible" and (
        state["plan"] or state["approval_requirements"]
    ):
        issues.append("infeasible_plan_released")
    if optimized and optimized["lines"] and not state["approval_requirements"]:
        issues.append("missing_review_gate")
    if scenario_id == "healthy" and risk_categories:
        issues.append("unexpected_healthy_scenario_risk")
    if scenario_id == "landed-cost" and optimized:
        cheapest = min(
            (offer for offer in offers.values() if offer["eligible"]),
            key=lambda offer: offer["landed_unit_cost"],
        )
        if cheapest["id"] not in {line["supplier_id"] for line in optimized["lines"]}:
            issues.append("least_cost_eligible_offer_missing")
    scores = [offer["score"] for offer in offers.values()]
    if scores != sorted(scores, reverse=True) or any(
        abs(sum(offer["breakdown"].values()) - offer["score"]) > 0.011
        for offer in offers.values()
    ):
        issues.append("inconsistent_supplier_scores")
    tools = [tool for event in state["trace"] for tool in event["tools"]]
    return {
        "scenario": scenario_id,
        "workflow_status": state["status"],
        "elapsed_ms": elapsed_ms,
        "risk_categories": sorted(risk_categories),
        "stockout_date": state["inventory"].get("stockout_date"),
        "solver_status": optimization.get("status"),
        "baseline_usd": baseline["total_cost"] if baseline is not None else None,
        "optimized_usd": optimized["total_cost"] if optimized is not None else None,
        "savings_usd": optimization.get("savings"),
        "objective_savings_usd": optimization.get("objective_savings"),
        "constraint_checks": plan_checks,
        "forecast_method": forecast.get("method"),
        "forecast_mae": forecast.get("mae"),
        "forecast_wape": forecast.get("wape"),
        "backtest_count": forecast.get("backtest_count"),
        "forecast_horizons": forecast.get("forecasts"),
        "approval_requirements": state["approval_requirements"],
        "tool_attempts": len(tools),
        "tool_failures": sum(tool["status"] != "completed" for tool in tools),
        "evaluation_issues": issues,
    }


def evaluate() -> dict:
    if set(EXPECTED) != set(engine.SCENARIOS):
        raise ValueError("Evaluation expectations must cover every scenario.")
    rows = [_measure(scenario_id) for scenario_id in engine.SCENARIOS]
    return {
        "fixture_seed": SEED,
        "scenario_count": len(rows),
        "scenarios_passed": sum(not row["evaluation_issues"] for row in rows),
        "scenario_completion_rate": sum(
            row["workflow_status"] != "failed" for row in rows
        )
        / len(rows),
        "solver_status_counts": Counter(row["solver_status"] for row in rows),
        "feasible_constraint_violations": sum(
            len(violations)
            for row in rows
            for violations in row["constraint_checks"].values()
        ),
        "tool_attempts": sum(row["tool_attempts"] for row in rows),
        "tool_failures": sum(row["tool_failures"] for row in rows),
        "mean_elapsed_ms": round(mean(row["elapsed_ms"] for row in rows), 3),
        "median_elapsed_ms": round(median(row["elapsed_ms"] for row in rows), 3),
        "rows": rows,
    }


if __name__ == "__main__":
    report = evaluate()
    print(json.dumps(report, indent=2))
    raise SystemExit(int(report["scenarios_passed"] != report["scenario_count"]))
