"""Exercise graph routing, procurement gating, and recovery."""

from app import engine, workflow


def test_disruption_returns_auditable_draft():
    events = []
    result = workflow.run_workflow(
        engine.scenario("supplier-disruption"), "disruption-run", events.append
    )

    assert result["status"] == "completed"
    assert result["id"] == "disruption-run"
    assert result["plan"]["status"] == "draft"
    assert result["plan"]["lines"]
    assert result["approval_requirements"]
    assert set(result["optimization"]["verification"].values()) == {True}
    assert result["final_recommendations"] == result["plan"]
    assert len(result["trace"]) == len(events) == 8
    assert {event["node"] for event in events} == {
        "initialize",
        "forecast",
        "inventory",
        "sourcing",
        "risk",
        "optimization",
        "planning",
        "finalize",
    }
    assert events[0]["route"] == "forecast + sourcing"
    assert events[-1]["route"] == "end"
    assert all(event["started_at"] and event["duration_ms"] >= 0 for event in events)
    assert {event["agent"] for event in events} == {
        "Supervisor Agent",
        "Demand Forecast Agent",
        "Inventory Agent",
        "Supplier Sourcing Agent",
        "Supply Chain Risk Agent",
        "Cost Optimization Agent",
        "Procurement Planning Agent",
    }


def test_infeasible_budget_skips_planning():
    scenario = engine.scenario("supplier-disruption", {"budget": 0})
    result = workflow.run_workflow(scenario, "infeasible-run")

    assert result["status"] == "infeasible"
    assert result["plan"] is None
    assert "planning" not in {event["node"] for event in result["trace"]}
    assert result["trace"][-2]["route"].startswith("finalize")
    assert result["errors"] == []
    assert result["optimization"]["feasible"] is False


def test_transient_failure_retries_then_succeeds(monkeypatch):
    attempts = 0
    underlying = engine.forecast

    def intermittently_unavailable(scenario):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise TimeoutError("Fixture timeout")
        return underlying(scenario)

    monkeypatch.setattr(engine, "forecast", intermittently_unavailable)
    result = workflow.run_workflow(engine.scenario("supplier-disruption"), "retry-run")
    event = next(event for event in result["trace"] if event["node"] == "forecast")

    assert result["status"] == "completed"
    assert attempts == 2
    assert event["retry_count"] == 1
    assert [tool["status"] for tool in event["tools"]] == ["retrying", "completed"]


def test_permanent_timeout_stops_after_retry_limit(monkeypatch):
    def unavailable(_):
        raise ConnectionError("Internal failure details should stay server-side")

    monkeypatch.setattr(engine, "suppliers", unavailable)
    result = workflow.run_workflow(engine.scenario("supplier-disruption"), "failed-run")

    assert result["status"] == "failed"
    assert result["plan"] is None
    assert {event["node"] for event in result["trace"]} == {
        "initialize",
        "forecast",
        "sourcing",
        "finalize",
    }
    event = next(event for event in result["trace"] if event["node"] == "sourcing")
    assert event["status"] == "failed"
    assert event["retry_count"] == workflow.MAX_ATTEMPTS - 1
    assert len(event["tools"]) == workflow.MAX_ATTEMPTS
    assert "Internal failure details" not in str(result["errors"])


def test_supervisor_withholds_a_plan_that_fails_verification(monkeypatch):
    underlying = engine.optimize

    def tampered(*args):
        output = underlying(*args)
        output["verification"]["deadlines"] = False
        return output

    monkeypatch.setattr(engine, "optimize", tampered)
    result = workflow.run_workflow(
        engine.scenario("supplier-disruption"), "invalid-run"
    )

    assert result["status"] == "failed"
    assert result["plan"] is None
    assert result["trace"][-1]["error"]


def test_unresolved_solver_status_is_a_failure(monkeypatch):
    def limited(*_):
        return {
            "status": "solver_limit",
            "feasible": False,
            "optimized": None,
            "baseline": None,
            "message": "No verified incumbent before timeout.",
        }

    monkeypatch.setattr(engine, "optimize", limited)
    result = workflow.run_workflow(
        engine.scenario("supplier-disruption"), "limited-run"
    )

    assert result["status"] == "failed"
    assert result["plan"] is None
    assert result["optimization"]["status"] == "solver_limit"
    assert "planning" not in {event["node"] for event in result["trace"]}
