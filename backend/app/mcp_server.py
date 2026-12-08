"""SupplyFlow AI MCP server over stdio. All operations use synthetic data."""

from collections import OrderedDict
from threading import Lock
from typing import Annotated, Any, Literal
from uuid import uuid4

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field

from app import engine
from app.erp import ERPProvider, Resource, SyntheticERPAdapter

mcp = FastMCP(
    "SupplyFlow AI",
    instructions="Read synthetic supply chain records and stage simulated procurement drafts.",
)
erp: ERPProvider = SyntheticERPAdapter()

Identifier = Annotated[str, Field(min_length=1, max_length=64)]
ScenarioId = Annotated[str, Field(min_length=1, max_length=64)]
RecordLimit = Annotated[int, Field(ge=1, le=500)]
JsonRecord = dict[str, Any]


class ToolIssue(BaseModel):
    code: str
    message: str


class RecordsResult(BaseModel):
    resource: str
    count: int
    records: list[JsonRecord]
    synthetic: Literal[True] = True


class StockoutResult(BaseModel):
    inventory: JsonRecord | None = None
    findings: list[JsonRecord] = Field(default_factory=list)
    error: ToolIssue | None = None


class SupplierComparison(BaseModel):
    offers: list[JsonRecord] = Field(default_factory=list)
    error: ToolIssue | None = None


class OptimizationResult(BaseModel):
    scenario_id: str
    optimization: JsonRecord | None = None
    error: ToolIssue | None = None


class DraftResult(BaseModel):
    draft_id: str | None = None
    status: Literal["draft", "pending_approval", "unavailable"]
    plan: JsonRecord | None = None
    error: ToolIssue | None = None
    synthetic: Literal[True] = True


class ScenarioOverrides(BaseModel):
    model_config = ConfigDict(extra="forbid")

    demand_increase: float | None = Field(default=None, ge=-95, le=300)
    lead_time: int | None = Field(default=None, ge=1, le=365)
    price_increase: float | None = Field(default=None, ge=-90, le=300)
    budget: float | None = Field(default=None, ge=0, le=10_000_000)
    deadline: int | None = Field(default=None, ge=1, le=365)
    safety_stock: int | None = Field(default=None, ge=0, le=100_000)
    capacity: int | None = Field(default=None, ge=0, le=100000)
    emergency: bool | None = None
    weights: dict[str, Annotated[float, Field(ge=0, le=100)]] | None = Field(
        None, max_length=12
    )


def read_records(
    resource: Resource, limit: int, **filters: str | tuple[str, ...] | None
) -> RecordsResult:
    normalized = {}
    for field, values in filters.items():
        if values:
            allowed = (values,) if isinstance(values, str) else values
            normalized[field] = tuple(value.casefold() for value in allowed)
    records = list(erp.read(resource, normalized, limit))
    return RecordsResult(resource=resource, count=len(records), records=records)


@mcp.tool()
def get_inventory_levels(
    sku: Identifier | None = None,
    warehouse: Identifier | None = None,
    limit: RecordLimit = 100,
) -> RecordsResult:
    """Read inventory balances for an optional SKU and warehouse."""
    return read_records("inventory", limit, sku=sku, warehouse=warehouse)


@mcp.tool()
def get_demand_history(sku: Identifier, limit: RecordLimit = 365) -> RecordsResult:
    """Read historical demand for a material."""
    return read_records("demand_history", limit, sku=sku)


@mcp.tool()
def get_supplier_catalog(
    sku: Identifier | None = None,
    supplier_id: Identifier | None = None,
    limit: RecordLimit = 100,
) -> RecordsResult:
    """Read synthetic supplier product offers."""
    return read_records("supplier_products", limit, sku=sku, supplier_id=supplier_id)


@mcp.tool()
def get_supplier_performance(
    supplier_id: Identifier | None = None, limit: RecordLimit = 100
) -> RecordsResult:
    """Read supplier delivery and quality history."""
    return read_records("supplier_performance", limit, supplier_id=supplier_id)


@mcp.tool()
def get_open_purchase_orders(
    sku: Identifier | None = None, limit: RecordLimit = 100
) -> RecordsResult:
    """Read open orders from the synthetic ERP."""
    return read_records("purchase_orders", limit, sku=sku, status=("open", "delayed"))


@mcp.tool()
def get_production_requirements(
    sku: Identifier | None = None,
    facility: Identifier | None = None,
    limit: RecordLimit = 100,
) -> RecordsResult:
    """Read plant material requirements."""
    return read_records("production_requirements", limit, sku=sku, facility=facility)


def resolve(
    scenario_id: str, overrides: ScenarioOverrides | None
) -> JsonRecord | ToolIssue:
    if scenario_id not in engine.SCENARIOS:
        return ToolIssue(
            code="unknown_scenario", message="Select an existing scenario."
        )
    try:
        return engine.scenario(
            scenario_id, overrides.model_dump(exclude_none=True) if overrides else {}
        )
    except ValueError as exc:
        return ToolIssue(code="invalid_overrides", message=str(exc))


@mcp.tool()
def calculate_stockout_risk(
    scenario_id: ScenarioId = "supplier-disruption",
    overrides: ScenarioOverrides | None = None,
) -> StockoutResult:
    """Forecast demand and return inventory exposure and supporting risk findings."""
    scenario = resolve(scenario_id, overrides)
    if isinstance(scenario, ToolIssue):
        return StockoutResult(error=scenario)
    forecast = engine.forecast(scenario)
    inventory = engine.inventory(scenario, forecast)
    return StockoutResult(
        inventory=inventory,
        findings=engine.risks(
            scenario, forecast, inventory, engine.suppliers(scenario)
        ),
    )


@mcp.tool()
def compare_suppliers(
    scenario_id: ScenarioId = "supplier-disruption",
    overrides: ScenarioOverrides | None = None,
) -> SupplierComparison:
    """Score synthetic suppliers with documented cost, reliability, and capacity criteria."""
    scenario = resolve(scenario_id, overrides)
    if isinstance(scenario, ToolIssue):
        return SupplierComparison(error=scenario)
    return SupplierComparison(offers=engine.suppliers(scenario))


@mcp.tool()
def optimize_procurement_plan(
    scenario_id: ScenarioId = "supplier-disruption",
    overrides: ScenarioOverrides | None = None,
) -> OptimizationResult:
    """Compute a constrained purchase plan with the same solver used by the API."""
    scenario = resolve(scenario_id, overrides)
    if isinstance(scenario, ToolIssue):
        return OptimizationResult(scenario_id=scenario_id, error=scenario)
    inventory = engine.inventory(scenario, engine.forecast(scenario))
    optimization = engine.optimize(scenario, inventory, engine.suppliers(scenario))
    return OptimizationResult(scenario_id=scenario_id, optimization=optimization)


DRAFT_LIMIT = 100
drafts: OrderedDict[str, DraftResult] = OrderedDict()
draft_lock = Lock()


@mcp.tool()
def create_draft_purchase_order(
    scenario_id: ScenarioId = "supplier-disruption",
    overrides: ScenarioOverrides | None = None,
) -> DraftResult:
    """Stage a feasible, synthetic draft in this MCP process."""
    result = optimize_procurement_plan(scenario_id, overrides)
    if result.error:
        return DraftResult(status="unavailable", error=result.error)
    if result.optimization is None or not result.optimization.get("feasible"):
        return DraftResult(
            status="unavailable",
            error=ToolIssue(
                code="infeasible_plan", message="A feasible plan is required."
            ),
        )
    plan = result.optimization.get("optimized")
    if not plan or not plan.get("lines"):
        return DraftResult(
            status="unavailable",
            error=ToolIssue(
                code="no_order_lines",
                message="The solver did not recommend a purchase.",
            ),
        )
    draft_id = str(uuid4())
    draft = DraftResult(draft_id=draft_id, status="draft", plan=plan)
    with draft_lock:
        drafts[draft_id] = draft
        if len(drafts) > DRAFT_LIMIT:
            drafts.popitem(last=False)
    return draft


@mcp.tool()
def request_human_approval(draft_id: Identifier) -> DraftResult:
    """Mark an existing MCP draft as pending approval. Only a human review can grant approval."""
    with draft_lock:
        draft = drafts.get(draft_id)
        if draft is None:
            return DraftResult(
                status="unavailable",
                error=ToolIssue(
                    code="draft_not_found", message="The MCP draft is unavailable."
                ),
            )
        pending = draft.model_copy(update={"status": "pending_approval"})
        drafts[draft_id] = pending
        return pending


if __name__ == "__main__":
    mcp.run(transport="stdio")
