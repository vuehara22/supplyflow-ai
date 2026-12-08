"""Deterministic evaluations of forecasting and procurement business rules."""

from copy import deepcopy
from math import ceil, sqrt

import numpy as np
import pytest

from app.engine import (
    DATA,
    SCENARIOS,
    dashboard_metrics,
    forecast,
    inventory,
    optimize,
    risks,
    scenario,
    suppliers,
)
from app.policy import search


def analysis(identifier="supplier-disruption", overrides=None):
    config = scenario(identifier, overrides)
    forecast_result = forecast(config)
    stock = inventory(config, forecast_result)
    offers = suppliers(config)
    return config, forecast_result, stock, offers


def test_seeded_demo_dataset_dimensions():
    assert len(DATA["suppliers"]) == 40
    assert len(DATA["inventory"]) == 100
    assert len(DATA["warehouses"]) == 3
    assert len(DATA["facilities"]) == 2
    assert sum(order["status"] == "Received" for order in DATA["purchase_orders"]) >= 200
    assert len(DATA["demand_history"]) == 36_500
    assert len(SCENARIOS) == 12


def test_forecast_uses_historical_backtests_and_applies_demand_uplift():
    scenario_config, forecast_result, _, _ = analysis()
    assert forecast_result["method"] == "Seasonal naive"
    assert [record["quantity"] for record in forecast_result["forecasts"]] == [132, 577, 1693]
    assert forecast_result["mae"] == 3
    assert forecast_result["wape"] == pytest.approx(0.2383)
    assert forecast_result["backtest_count"] == 56
    assert forecast_result["mae"] == min(score["mae"] for score in forecast_result["backtest"].values())
    scenario_config["demand_increase"] = 0
    no_uplift = forecast(scenario_config)
    assert no_uplift["mae"] == forecast_result["mae"]
    assert no_uplift["forecasts"][1]["quantity"] < forecast_result["forecasts"][1]["quantity"]


def test_zero_demand_has_no_wape_or_unjustified_stockout():
    config = scenario("healthy")
    config["production_quantity"] = 0
    config["demand_history"] = [{"date": entry["date"], "quantity": 0} for entry in config["demand_history"]]
    result = forecast(config)
    assert result["mae"] == 0
    assert result["wape"] is None
    assert all(entry["quantity"] == 0 for entry in result["forecasts"])
    stock = inventory(config, result)
    assert stock["days_remaining"] is None
    assert stock["stockout_date"] is None
    assert stock["required_quantity"] == 0


def test_reorder_point_and_production_exposure():
    config, forecast_result, stock, offers = analysis()
    sigma = np.std([entry["quantity"] for entry in forecast_result["history"][-56:]], ddof=1)
    safety = max(config["safety_stock"], ceil(1.645 * sigma * sqrt(config["lead_time"])))
    assert stock["safety_stock"] == safety
    assert stock["reorder_point"] == ceil(forecast_result["daily_demand"] * config["lead_time"] + safety)
    assert stock["stockout_date"] == "2026-01-07"
    assert stock["production_shortage"] == 44
    observed = {risk["category"]: risk["kind"] for risk in risks(config, forecast_result, stock, offers)}
    assert observed["supplier_delay"] == "Observed"
    assert observed["stockout"] == "Projected"


def test_supplier_scoring_and_eligibility():
    _, _, _, offers = analysis()
    by_id = {offer["id"]: offer for offer in offers}
    assert by_id["SUP-03"]["landed_unit_cost"] == 21.00
    assert by_id["SUP-03"]["eligible"]
    assert not by_id["SUP-04"]["eligible"]
    assert not by_id["SUP-05"]["approved"]
    assert not by_id["SUP-05"]["eligible"]
    assert all(0 <= offer["score"] <= 100 for offer in offers)
    weights = dict.fromkeys(offers[0]["breakdown"], 0)
    weights["cost"] = 1
    _, _, _, cost_ranked = analysis(overrides={"weights": weights})
    assert cost_ranked[0]["id"] == "SUP-04"
    assert not cost_ranked[0]["eligible"]


def test_primary_solution_verifies_mandatory_procurement_rules():
    config, _, stock, offers = analysis()
    result = optimize(config, stock, offers)
    assert result["status"] == "optimal"
    assert all(result["verification"].values())
    solution = result["optimized"]
    catalog = {offer["id"]: offer for offer in offers}
    assert solution["total_cost"] == 6609
    assert result["baseline"]["total_cost"] == 6783
    assert result["savings"] == 174
    assert sum(line["quantity"] for line in solution["lines"]) == stock["required_quantity"]
    assert solution["total_cost"] <= config["budget"]
    for line in solution["lines"]:
        offer = catalog[line["supplier_id"]]
        assert offer["approved"] and offer["eligible"]
        assert offer["moq"] <= line["quantity"] <= offer["capacity"]
        assert line["quantity"] <= stock["required_quantity"] * config["concentration_limit"]
        assert line["total_cost"] == line["quantity"] * line["landed_unit_cost"]


@pytest.mark.parametrize(("identifier", "message"), [
    ("budget-reduction", "budget"),
    ("demand-surge", "deliver 390 units"),
    ("minimum-order-conflict", "below MOQ"),
    ("critical-stockout", "1-day delivery"),
])
def test_infeasible_cases_explain_material_constraint_conflicts(identifier, message):
    config, _, stock, offers = analysis(identifier)
    result = optimize(config, stock, offers)
    assert result["status"] == "infeasible"
    assert not result["feasible"]
    assert result["optimized"] is None
    assert any(message in violation for violation in result["violations"])


def test_concentration_conflict_is_a_hard_constraint():
    config, _, stock, offers = analysis()
    single_source = deepcopy(offers)
    for offer in single_source:
        if offer["id"] != "SUP-02":
            offer["eligible"] = False
        else:
            offer["capacity"] = 500
    result = optimize(config, stock, single_source)
    assert result["status"] == "infeasible"
    assert result["violations"] == ["A single qualified supplier would exceed the maximum concentration share."]


def test_emergency_quote_requires_enabled_policy_and_includes_premium():
    _, _, _, disabled = analysis()
    config, _, _, enabled = analysis(overrides={"emergency": True})
    assert config["emergency"]
    assert not next(row for row in disabled if row["id"] == "SUP-06")["eligible"]
    expedited = next(row for row in enabled if row["id"] == "SUP-06")
    assert expedited["eligible"]
    assert expedited["landed_unit_cost"] == 28.50


def test_healthy_and_excess_inventory_create_no_purchase_lines():
    config, forecast_result, stock, offers = analysis("healthy")
    assert not risks(config, forecast_result, stock, offers)
    assert optimize(config, stock, offers)["optimized"]["lines"] == []
    config, forecast_result, stock, offers = analysis("excess-inventory")
    assert stock["excess_units"] > 0
    assert any(row["category"] == "excess_inventory" for row in risks(config, forecast_result, stock, offers))


def test_dashboard_values_are_computed_from_fixture_records():
    metrics = dashboard_metrics()
    received = [order for order in DATA["purchase_orders"] if order["status"] == "Received"]
    assert metrics["open_purchase_orders"] == len(DATA["purchase_orders"]) - len(received)
    assert metrics["procurement_spend"] == round(sum(row["unit_cost"] * row["quantity"] for row in received), 2)
    assert metrics["critical_stockout_risks"] > 0


def test_threshold_configuration_matches_policy_evidence(monkeypatch):
    monkeypatch.setenv("SUPPLYFLOW_APPROVAL_THRESHOLD", "7250.50")
    assert scenario("supplier-disruption")["approval_threshold"] == 7250.5
    answer = search("When is CFO approval required?")
    assert "USD 7,250.50" in answer["answer"]


@pytest.mark.parametrize("invalid", ["NaN", "-1", "10000001", "100.001"])
def test_invalid_threshold_configuration_is_rejected(monkeypatch, invalid):
    monkeypatch.setenv("SUPPLYFLOW_APPROVAL_THRESHOLD", invalid)
    with pytest.raises(ValueError, match="SUPPLYFLOW_APPROVAL_THRESHOLD"):
        scenario("supplier-disruption")


def test_risk_checks_include_reliability_and_stockout_adjusted_capacity():
    config, forecast_result, stock, offers = analysis("unreliable-supplier")
    reliability = [row for row in risks(config, forecast_result, stock, offers) if row["category"] == "supplier_reliability"]
    assert len(reliability) == 1
    assert "61%" in reliability[0]["evidence"]
    config, forecast_result, stock, offers = analysis("critical-stockout")
    assert any(row["category"] == "capacity_limit" and "day 1" in row["evidence"] for row in risks(config, forecast_result, stock, offers))
