"""Deterministic LangGraph orchestration for synthetic procurement analysis."""

from __future__ import annotations

import logging
import operator
import time
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app import engine

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
MAX_GRAPH_STEPS = 16
WorkflowStatus = Literal["completed", "infeasible", "failed"]


class ToolExecution(TypedDict):
    name: str
    status: str
    duration_ms: float
    input_summary: str
    output_summary: str


class TraceEvent(TypedDict):
    node: str
    agent: str
    status: str
    started_at: str
    duration_ms: float
    input_summary: str
    output_summary: str
    tools: list[ToolExecution]
    retry_count: int
    route: str
    error: str | None


class WorkflowState(TypedDict, total=False):
    """Node outputs have a single writer, except merged trace, errors, and messages."""

    id: str
    objective: str
    scenario: dict[str, Any]
    scenario_id: str
    constraints: dict[str, Any]
    forecast: dict[str, Any]
    inventory: dict[str, Any]
    suppliers: list[dict[str, Any]]
    risks: list[dict[str, Any]]
    optimization: dict[str, Any]
    candidate_plans: list[dict[str, Any]]
    plan: dict[str, Any] | None
    final_recommendations: dict[str, Any] | None
    approval_requirements: list[str]
    agent_messages: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    trace: Annotated[list[TraceEvent], operator.add]
    status: WorkflowStatus


def _duration(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 3)


def _node(
    name: str,
    agent: str,
    operation: Callable[[WorkflowState], tuple[WorkflowState, str, str]],
    *,
    service: str | None = None,
    failure_route: str = "finalize",
) -> Callable[[WorkflowState], WorkflowState]:
    def execute(state: WorkflowState) -> WorkflowState:
        started_at = datetime.now(UTC).isoformat()
        start = time.perf_counter()
        input_summary = (
            f"Scenario {state.get('scenario_id', state['scenario'].get('id', 'unknown'))}, "
            f"material {state['scenario'].get('sku', 'unknown')}."
        )
        tools: list[ToolExecution] = []
        error = None
        outcome = "completed"
        for attempt in range(MAX_ATTEMPTS):
            tool_start = time.perf_counter()
            try:
                update, output_summary, route = operation(state)
                if service:
                    tools.append(
                        {
                            "name": service,
                            "status": "completed",
                            "duration_ms": _duration(tool_start),
                            "input_summary": input_summary,
                            "output_summary": output_summary,
                        }
                    )
                break
            except Exception as exc:
                retryable = isinstance(exc, (TimeoutError, ConnectionError))
                retry = retryable and attempt + 1 < MAX_ATTEMPTS
                output_summary = (
                    "Transient service error. Retrying."
                    if retry
                    else f"{agent} could not complete analysis ({type(exc).__name__})."
                )
                if service:
                    tools.append(
                        {
                            "name": service,
                            "status": "retrying" if retry else "failed",
                            "duration_ms": _duration(tool_start),
                            "input_summary": input_summary,
                            "output_summary": output_summary,
                        }
                    )
                if retry:
                    time.sleep(0.02 * (2**attempt))
                    continue
                logger.exception(
                    "workflow_node_failed",
                    extra={"run_id": state["id"], "node": name, "retry_count": attempt},
                )
                outcome = "failed"
                error = output_summary
                update = {"errors": [output_summary]}
                route = failure_route
                if name == "finalize":
                    update["status"] = "failed"
                    update["plan"] = None
                    update["approval_requirements"] = []
                break
        event: TraceEvent = {
            "node": name,
            "agent": agent,
            "status": outcome,
            "started_at": started_at,
            "duration_ms": _duration(start),
            "input_summary": input_summary,
            "output_summary": output_summary,
            "tools": tools,
            "retry_count": attempt,
            "route": route,
            "error": error,
        }
        logger.info(
            "workflow_node_finished",
            extra={
                "run_id": state["id"],
                "node": name,
                "status": outcome,
                "duration_ms": event["duration_ms"],
                "route": route,
            },
        )
        update["trace"] = [event]
        update["agent_messages"] = [output_summary]
        return update

    return execute


def _initialize(state: WorkflowState) -> tuple[WorkflowState, str, str]:
    scenario = state["scenario"]
    constraints = {
        key: scenario[key]
        for key in ("budget", "deadline", "safety_stock", "capacity", "emergency")
    }
    return (
        {
            "objective": "Minimize total procurement cost within mandatory purchasing controls.",
            "scenario_id": scenario["id"],
            "constraints": constraints,
        },
        f"Loaded synthetic scenario {scenario['title']} and its purchasing constraints.",
        "forecast + sourcing",
    )


def _forecast(state: WorkflowState) -> tuple[WorkflowState, str, str]:
    result = engine.forecast(state["scenario"])
    return (
        {"forecast": result},
        "Calculated forecast horizons and historical backtest errors.",
        "check_inputs",
    )


def _source(state: WorkflowState) -> tuple[WorkflowState, str, str]:
    offers = engine.suppliers(state["scenario"])
    return (
        {"suppliers": offers},
        f"Evaluated {len(offers)} supplier offers against sourcing criteria.",
        "check_inputs",
    )


def _inventory(state: WorkflowState) -> tuple[WorkflowState, str, str]:
    result = engine.inventory(state["scenario"], state["forecast"])
    return (
        {"inventory": result},
        "Calculated stockout and reorder exposure from on-hand inventory and expected demand.",
        "risk",
    )


def _risk(state: WorkflowState) -> tuple[WorkflowState, str, str]:
    findings = engine.risks(
        state["scenario"], state["forecast"], state["inventory"], state["suppliers"]
    )
    return (
        {"risks": findings},
        f"Recorded {len(findings)} risk findings with supporting evidence.",
        "optimization",
    )


def _optimize(state: WorkflowState) -> tuple[WorkflowState, str, str]:
    result = engine.optimize(state["scenario"], state["inventory"], state["suppliers"])
    candidates = [
        plan for plan in (result["baseline"], result["optimized"]) if plan is not None
    ]
    return (
        {"optimization": result, "candidate_plans": candidates},
        f"Solver status: {result['status']}. {result['message']}",
        "planning" if result["feasible"] else f"finalize ({result['status']})",
    )


def _plan(state: WorkflowState) -> tuple[WorkflowState, str, str]:
    scenario = state["scenario"]
    result = state["optimization"]
    recommended = result["optimized"]
    lines = recommended["lines"]
    cost = recommended["total_cost"]
    budget = scenario["budget"]
    requirements = []
    if cost >= scenario.get("approval_threshold", 5000) and cost > 0:
        requirements.append("High-value purchase")
    if any(line["emergency"] for line in lines):
        requirements.append("Emergency procurement")
    supplier_units: dict[str, int] = {}
    for line in lines:
        supplier = line["supplier_id"]
        supplier_units[supplier] = supplier_units.get(supplier, 0) + line["quantity"]
    total_units = sum(supplier_units.values())
    if total_units and max(supplier_units.values()) / total_units >= min(
        0.6, scenario.get("concentration_limit", 0.75)
    ):
        requirements.append("Significant supplier concentration")
    if lines and not requirements:
        requirements.append("Sandbox purchase plan review")
    plan = {
        "id": state["id"],
        "status": "draft",
        "supplier_count": len(supplier_units),
        "total_cost": cost,
        "lines": lines,
        "budget_impact": {
            "budget": budget,
            "total_cost": cost,
            "remaining": round(budget - cost, 2),
            "utilization": round(cost / budget, 4) if budget else 0,
        },
        "rationale": (
            "Recommended quantities cover modeled material requirements and passed "
            "the solver's mandatory purchasing checks."
            if lines
            else "Projected inventory satisfies the modeled material requirements."
        ),
        "related_risks": [finding["category"] for finding in state["risks"]],
        "alternative": result["baseline"],
        "required_approvals": requirements,
    }
    return (
        {"plan": plan, "approval_requirements": requirements},
        f"Prepared a synthetic plan with {len(lines)} lines and {len(requirements)} review triggers.",
        "finalize",
    )


def _finalize(state: WorkflowState) -> tuple[WorkflowState, str, str]:
    if state.get("errors"):
        return (
            {"status": "failed", "plan": None},
            "Analysis stopped after a node failure.",
            "end",
        )
    result = state["optimization"]
    if not result["feasible"]:
        if result["status"] != "infeasible":
            return (
                {
                    "status": "failed",
                    "plan": None,
                    "errors": [
                        "The solver did not produce a verified feasibility result."
                    ],
                },
                "Withheld a procurement draft because solver verification is incomplete.",
                "end",
            )
        return (
            {"status": "infeasible", "plan": None},
            "Recorded solver diagnostics and withheld the procurement draft.",
            "end",
        )
    plan = state["plan"]
    verification = result["verification"]
    mandatory = (
        "quantities",
        "budget",
        "approved",
        "deadlines",
        "capacity",
        "moq",
        "concentration",
    )
    if plan is None or not all(verification.get(key) is True for key in mandatory):
        raise ValueError("The candidate failed mandatory purchasing validation.")
    total = sum(
        (Decimal(str(line["total_cost"])) for line in plan["lines"]), Decimal(0)
    )
    if total != Decimal(str(plan["total_cost"])) or total > Decimal(
        str(state["constraints"]["budget"])
    ):
        raise ValueError("The candidate total failed reconciliation.")
    return (
        {"status": "completed", "final_recommendations": plan},
        "Validated candidate totals and mandatory controls. Draft awaits any required review.",
        "end",
    )


def _route(target: str) -> Callable[[WorkflowState], str]:
    def decide(state: WorkflowState) -> str:
        return "finalize" if state.get("errors") else target

    return decide


def _after_optimization(state: WorkflowState) -> str:
    if state.get("errors") or not state["optimization"]["feasible"]:
        return "finalize"
    return "planning"


def _initialize_route(state: WorkflowState) -> str | list[str]:
    if state.get("errors"):
        return "finalize"
    return ["forecast", "sourcing"]


def _build_graph():
    graph = StateGraph(WorkflowState)
    graph.add_node("initialize", _node("initialize", "Supervisor Agent", _initialize))
    graph.add_node(
        "forecast",
        _node(
            "forecast",
            "Demand Forecast Agent",
            _forecast,
            service="forecast",
            failure_route="check_inputs",
        ),
    )
    graph.add_node(
        "sourcing",
        _node(
            "sourcing",
            "Supplier Sourcing Agent",
            _source,
            service="compare_suppliers",
            failure_route="check_inputs",
        ),
    )
    graph.add_node("check_inputs", lambda _: {})
    graph.add_node(
        "inventory",
        _node(
            "inventory",
            "Inventory Agent",
            _inventory,
            service="calculate_stockout_risk",
        ),
    )
    graph.add_node(
        "risk",
        _node("risk", "Supply Chain Risk Agent", _risk, service="evaluate_risks"),
    )
    graph.add_node(
        "optimization",
        _node(
            "optimization",
            "Cost Optimization Agent",
            _optimize,
            service="optimize_procurement_plan",
        ),
    )
    graph.add_node("planning", _node("planning", "Procurement Planning Agent", _plan))
    graph.add_node(
        "finalize",
        _node("finalize", "Supervisor Agent", _finalize, failure_route="end"),
    )
    graph.add_edge(START, "initialize")
    graph.add_conditional_edges(
        "initialize", _initialize_route, ["forecast", "sourcing", "finalize"]
    )
    graph.add_edge(["forecast", "sourcing"], "check_inputs")
    graph.add_conditional_edges(
        "check_inputs", _route("inventory"), ["inventory", "finalize"]
    )
    graph.add_conditional_edges("inventory", _route("risk"), ["risk", "finalize"])
    graph.add_conditional_edges(
        "risk", _route("optimization"), ["optimization", "finalize"]
    )
    graph.add_conditional_edges(
        "optimization", _after_optimization, ["planning", "finalize"]
    )
    graph.add_edge("planning", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()


WORKFLOW = _build_graph()


def run_workflow(
    scenario: dict[str, Any],
    run_id: str,
    on_event: Callable[[TraceEvent], None] | None = None,
) -> WorkflowState:
    """Run the bounded graph and optionally publish committed node updates."""
    initial: WorkflowState = {
        "id": run_id,
        "status": "failed",
        "scenario": scenario,
        "forecast": {},
        "inventory": {},
        "suppliers": [],
        "risks": [],
        "optimization": {},
        "candidate_plans": [],
        "plan": None,
        "final_recommendations": None,
        "approval_requirements": [],
        "errors": [],
        "trace": [],
        "agent_messages": [],
    }
    final = initial
    for mode, payload in WORKFLOW.stream(
        initial,
        config={"recursion_limit": MAX_GRAPH_STEPS, "max_concurrency": 2},
        stream_mode=["updates", "values"],
    ):
        if mode == "values":
            final = payload
        elif on_event:
            for update in payload.values():
                for event in (update or {}).get("trace", ()):
                    try:
                        on_event(event)
                    except Exception:
                        logger.exception(
                            "workflow_observer_failed", extra={"run_id": run_id}
                        )
    return final
