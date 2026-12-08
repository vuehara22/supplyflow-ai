"""Integer procurement planning with cents-based costs and explicit hard constraints."""

from datetime import date, timedelta
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from math import ceil

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

SOLVER_SECONDS = 2.0


def _cents(value: float) -> int:
    return int((Decimal(str(value)) * 100).quantize(Decimal(1), ROUND_HALF_UP))


def _schedule(s: dict, i: dict) -> tuple[list[tuple[int, int]], int]:
    """Require replenishment by the earlier of stockout and contractual deadline."""
    deadline = min(s["deadline"], i["days_to_stockout"] or s["deadline"])
    return [(deadline, i["required_quantity"])], deadline


def _plan(s: dict, offers: list[dict], quantities: list[int], holding_units: list[int]) -> dict:
    lines = []
    for offer, quantity, holding in zip(offers, quantities, holding_units):
        if not quantity:
            continue
        lines.append({
            "supplier_id": offer["id"], "supplier": offer["name"], "sku": s["sku"], "quantity": quantity,
            "unit_cost": offer["unit_price"], "landed_unit_cost": offer["landed_unit_cost"],
            "total_cost": _cents(offer["landed_unit_cost"]) * quantity / 100,
            "holding_cost": holding * quantity / 100,
            "delivery_date": (date.fromisoformat(s["as_of"]) + timedelta(days=offer["lead_time"])).isoformat(),
            "warehouse": s["warehouse"], "emergency": offer["emergency"],
        })
    total = round(sum(line["total_cost"] for line in lines), 2)
    holding_cost = round(sum(line["holding_cost"] for line in lines), 2)
    return {
        "total_cost": total, "holding_cost": holding_cost, "objective_cost": round(total + holding_cost, 2),
        "lines": lines, "feasible": True,
    }


def optimize(s: dict, i: dict, offers: list[dict]) -> dict:
    """Minimize landed plus modeled holding cost on an integer allocation."""
    required = i["required_quantity"]
    schedule, deadline = _schedule(s, i)
    eligible = [offer for offer in offers if offer["eligible"]]
    limit = Decimal(str(s["concentration_limit"]))
    budget = int((Decimal(str(s["budget"])) * 100).to_integral_value(rounding=ROUND_FLOOR))
    eligible_deadline = [offer for offer in eligible if offer["lead_time"] <= deadline]
    status_messages = {
        "optimal": "HiGHS proved the lowest modeled cost under the mandatory constraints.",
        "feasible_limit": "A verified allocation was found before the solver limit. Optimality is unproven.",
        "infeasible": "No plan satisfies all mandatory procurement constraints.",
        "solver_limit": "The solver reached a limit before finding a verified allocation.",
        "solver_error": "The solver could not return a verified allocation.",
        "no_purchase_required": "On-hand stock already covers the scenario requirement.",
    }

    def result(status, baseline=None, optimized=None, violations=None, verification=None):
        holding_adjusted = round(baseline["objective_cost"] - optimized["objective_cost"], 2) if baseline and optimized else None
        return {
            "status": status, "feasible": optimized is not None, "required_quantity": required,
            "baseline": baseline, "optimized": optimized,
            "savings": round(baseline["total_cost"] - optimized["total_cost"], 2) if baseline and optimized else None,
            "objective_savings": holding_adjusted, "violations": violations or [], "verification": verification or {},
            "message": status_messages[status], "effective_deadline_days": deadline,
            "baseline_policy": "Qualified suppliers prioritized by on-time delivery while respecting the same hard constraints.",
        }

    if required <= 0:
        empty = _plan(s, [], [], [])
        return result("no_purchase_required", empty, empty, verification={
            constraint: True
            for constraint in ("quantities", "budget", "approved", "deadlines", "capacity", "moq", "concentration")
        })

    violations = []
    if not eligible_deadline:
        violations.append(f"No offer passes the supplier, minimum-order, and {deadline}-day delivery controls.")
        for offer in offers:
            if offer["approved"] and offer["capacity"] < offer["moq"]:
                violations.append(f"{offer['name']}: capacity {offer['capacity']} is below MOQ {offer['moq']}.")
        return result("infeasible", violations=violations)

    eligible = eligible_deadline
    n = len(eligible)
    capacity = np.array([offer["capacity"] for offer in eligible])
    minimum = np.array([offer["moq"] for offer in eligible])
    landed = np.array([_cents(offer["landed_unit_cost"]) for offer in eligible])
    holding_units = [
        _cents(offer["landed_unit_cost"] * s["carrying_rate"] * max(0, s["planning_horizon"] - offer["lead_time"]) / 365)
        for offer in eligible
    ]
    if int(np.sum(capacity)) < required:
        violations.append(f"Qualified suppliers can deliver {int(np.sum(capacity))} units by day {deadline}; {required} are required.")
    if n == 1 and limit < 1:
        violations.append("A single qualified supplier would exceed the maximum concentration share.")
    cost_floor = int(np.min(landed)) * required
    if cost_floor > budget:
        violations.append(f"The landed-cost lower bound of ${cost_floor / 100:,.2f} exceeds the ${budget / 100:,.2f} budget.")
    if violations:
        return result("infeasible", violations=violations)

    # q is the quantity, y is a binary switch enabling the MOQ and capacity constraints.
    zeros = np.zeros(n)
    ones = np.ones(n)
    weights = np.concatenate([landed + np.array(holding_units), zeros])
    rows = []

    def constrain(coefficients, lower, upper, label):
        rows.append((coefficients, lower, upper, label))

    constrain(np.concatenate([landed, zeros]), -np.inf, budget, "budget")
    for day, due in schedule:
        arrives = np.array([int(offer["lead_time"] <= day) for offer in eligible])
        constrain(np.concatenate([arrives, zeros]), due, np.inf, "quantity and delivery deadline")
    concentration = float(limit)
    for index in range(n):
        unit = np.eye(n)[index]
        constrain(np.concatenate([unit, -capacity[index] * unit]), -np.inf, 0, "capacity")
        constrain(np.concatenate([unit, -minimum[index] * unit]), 0, np.inf, "minimum order")
        constrain(np.concatenate([unit - concentration * ones, zeros]), -np.inf, 0, "concentration")

    bounds = Bounds(np.zeros(n * 2), np.concatenate([capacity, ones]))

    def solve(objective, omit=None):
        included = [row for row in rows if row[3] != omit]
        return milp(
            c=objective, bounds=bounds, integrality=np.ones(n * 2),
            constraints=LinearConstraint([row[0] for row in included], [row[1] for row in included], [row[2] for row in included]),
            options={"time_limit": SOLVER_SECONDS, "mip_rel_gap": 0},
        )

    def verify(quantities):
        total = sum(quantities)
        return {
            "quantities": total >= required,
            "budget": sum(int(cost) * quantity for cost, quantity in zip(landed, quantities)) <= budget,
            "approved": all(not quantity or offer["approved"] for offer, quantity in zip(eligible, quantities)),
            "deadlines": all(
                sum(quantity for offer, quantity in zip(eligible, quantities) if offer["lead_time"] <= day) >= due
                for day, due in schedule
            ),
            "capacity": all(0 <= quantity <= cap for quantity, cap in zip(quantities, capacity)),
            "moq": all(not quantity or quantity >= moq for quantity, moq in zip(quantities, minimum)),
            "concentration": all(Decimal(quantity) <= limit * total for quantity in quantities),
        }

    solution = solve(weights)
    if solution.status == 2:
        # Test individual conflicts only for diagnostic text. Relaxed plans are never returned.
        for label in ("budget", "minimum order", "concentration"):
            diagnostic = solve(weights, omit=label)
            if diagnostic.status == 0:
                violations.append(f"The {label} conflicts with the other mandatory constraints.")
        if not violations:
            violations.append("Qualified capacity, minimum order quantities, delivery, concentration, and budget do not admit a joint allocation.")
        return result("infeasible", violations=violations)
    if solution.status not in (0, 1):
        return result("solver_error")
    if solution.x is None:
        return result("solver_limit" if solution.status == 1 else "solver_error")
    quantities = [round(quantity) for quantity in solution.x[:n]]
    verification = verify(quantities)
    if not all(verification.values()):
        return result("solver_error", violations=[key for key, passed in verification.items() if not passed], verification=verification)
    optimized = _plan(s, eligible, quantities, holding_units)
    # Unit reliability weights prefer a reliable supplier for every unit, while staying positive to discourage unnecessary volume.
    priorities = np.array([1 + ceil((1 - offer["on_time"]) * 1000) for offer in eligible])
    baseline_solution = solve(np.concatenate([priorities, zeros]))
    baseline = None
    if baseline_solution.x is not None and baseline_solution.status in (0, 1):
        baseline_quantities = [round(quantity) for quantity in baseline_solution.x[:n]]
        if all(verify(baseline_quantities).values()):
            baseline = _plan(s, eligible, baseline_quantities, holding_units)
    return result("optimal" if solution.status == 0 else "feasible_limit", baseline, optimized, verification=verification)
